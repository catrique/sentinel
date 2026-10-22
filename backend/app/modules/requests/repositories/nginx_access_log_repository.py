from collections import deque
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import sqlite3
from threading import RLock
from typing import BinaryIO, Literal

from app.core.state_store import StateStore
from app.modules.requests.entities.request_event import RequestEvent
from app.modules.requests.parsers.nginx_json_log_parser import NginxJsonLogParser
from app.modules.requests.services.application_matcher import ApplicationMatcher
from app.modules.requests.services.ignored_request_paths import IgnoredRequestPaths
from app.modules.requests.services.request_path_normalizer import RequestPathNormalizer

CollectionState = Literal[
    'available',
    'disabled',
    'not_configured',
    'missing',
    'inaccessible',
    'empty',
    'partial',
    'pending',
    'storage_error',
    'invalid_format',
]
READ_BLOCK_SIZE = 64 * 1024
MAX_BATCH_BYTES = 4 * 1024 * 1024
MAX_TAIL_BYTES = 16 * 1024 * 1024
MAX_LINE_BYTES = 1024 * 1024
TAIL_MARKER_SIZE = 128


@dataclass(frozen=True, slots=True)
class RepositorySnapshot:
    events: tuple[RequestEvent, ...]
    state: CollectionState
    invalid_lines: int
    truncated: bool
    last_ingest_at: datetime | None = None
    source_exists: bool | None = None
    source_readable: bool | None = None
    coverage_start: datetime | None = None
    coverage_end: datetime | None = None
    last_checked_at: datetime | None = None
    source_states: tuple[str, ...] = ()
    source_diagnostics: tuple[dict, ...] = ()

    @property
    def telemetry_active(self) -> bool:
        return self.state in {'available', 'empty', 'partial'}


class NginxAccessLogRepository:
    def __init__(
        self,
        enabled: bool,
        log_path: Path | None,
        max_events: int,
        application_matcher: ApplicationMatcher,
        parser: NginxJsonLogParser | None = None,
        path_normalizer: RequestPathNormalizer | None = None,
        ignored_paths: IgnoredRequestPaths | None = None,
        state_store: StateStore | None = None,
    ) -> None:
        self.enabled = enabled
        self.log_path = log_path
        self.max_events = max_events
        self.application_matcher = application_matcher
        self.parser = parser or NginxJsonLogParser()
        self.path_normalizer = path_normalizer or RequestPathNormalizer()
        self.ignored_paths = ignored_paths or IgnoredRequestPaths()
        self.state_store = state_store
        self._events: deque[RequestEvent] = deque(maxlen=max_events)
        self._lock = RLock()
        self._initialized = False
        self._file_identity: tuple[int, int] | None = None
        self._position = 0
        self._pending = b''
        self._discarding_long_line = False
        self._tail_marker = b''
        self._checkpoint_marker_hash: bytes | None = None
        self._checkpoint_marker_size = 0
        self._truncated = False
        self._last_ingest_at: datetime | None = None
        self._last_successful_read_at: datetime | None = None
        self._uncorrelated_events = 0
        self._latest_snapshot: RepositorySnapshot | None = None

    def current(self) -> RepositorySnapshot:
        with self._lock:
            return self._latest_snapshot or RepositorySnapshot((), 'pending', 0, False)

    def refresh(self) -> RepositorySnapshot:
        with self._lock:
            if not self.enabled:
                return self._snapshot(
                    'disabled',
                    source_exists=None,
                    source_readable=None,
                )
            if self.log_path is None:
                return self._snapshot(
                    'not_configured',
                    source_exists=False,
                    source_readable=False,
                )

            source_exists: bool | None = None
            previous_ingest_at = self._last_ingest_at
            previous_invalid_lines = self.parser.invalid_lines
            previous_parsed_lines = self.parser.parsed_lines
            previous_uncorrelated = self._uncorrelated_events
            try:
                stat = self.log_path.stat()
                source_exists = True
                identity = (stat.st_dev, stat.st_ino)
                if not self._initialized and self.state_store is not None:
                    checkpoint = self.state_store.checkpoint(self.log_path)
                    if checkpoint and checkpoint[:2] == identity and stat.st_size >= checkpoint[2]:
                        with self._open_log() as log_file:
                            marker_start = checkpoint[2] - checkpoint[4]
                            log_file.seek(marker_start)
                            marker = log_file.read(checkpoint[4])
                            valid = hashlib.sha256(marker).digest() == checkpoint[3]
                        if valid:
                            self._position = checkpoint[2]
                            self._file_identity = identity
                            self._tail_marker = marker
                            self._initialized = True
                    elif checkpoint and checkpoint[:2] != identity:
                        # A new active file may have appeared while Sentinel was down.
                        # The old inode can still be present as a rotated sibling.
                        self._file_identity = checkpoint[:2]
                        self._position = checkpoint[2]
                        self._checkpoint_marker_hash = checkpoint[3]
                        self._checkpoint_marker_size = checkpoint[4]
                        self._initialized = True
                reset_required = (
                    not self._initialized
                    or identity != self._file_identity
                    or stat.st_size < self._position
                    or not self._tail_marker_matches(stat.st_size)
                )
                if reset_required:
                    rotation_gap = False
                    if self._initialized and identity != self._file_identity:
                        rotation_gap = not self._catch_up_rotated_file()
                    self._reload_tail(identity, preserve_events=self._initialized)
                    self._truncated = self._truncated or rotation_gap
                elif stat.st_size > self._position:
                    self._read_appended_lines()
            except FileNotFoundError:
                self._reset_file_state()
                return self._snapshot(
                    'missing',
                    source_exists=False,
                    source_readable=False,
                )
            except (OSError, PermissionError):
                return self._snapshot(
                    'inaccessible',
                    source_exists=source_exists,
                    source_readable=False,
                )
            except sqlite3.Error:
                # The SQLite transaction rolled back. Reopen from the last
                # durable checkpoint on the next pass, never from RAM offset.
                self._reset_file_state()
                self._last_ingest_at = previous_ingest_at
                self.parser.invalid_lines = previous_invalid_lines
                self.parser.parsed_lines = previous_parsed_lines
                self._uncorrelated_events = previous_uncorrelated
                return self._snapshot(
                    'storage_error', source_exists=source_exists, source_readable=True,
                )

            self._last_successful_read_at = datetime.now(timezone.utc)
            return self._snapshot(
                'available' if self._events else 'empty',
                source_exists=True,
                source_readable=True,
            )

    def _reload_tail(self, identity: tuple[int, int], preserve_events: bool = False) -> None:
        if not preserve_events:
            self._events.clear()
        self._pending = b''
        self._discarding_long_line = False
        self._checkpoint_marker_hash = None
        self._checkpoint_marker_size = 0
        self._truncated = self._truncated if preserve_events else False

        with self._open_log() as log_file:
            log_file.seek(0, 2)
            file_size = log_file.tell()
            data, started_after_file_start = self._read_recent_data(log_file)
            complete_lines = self._complete_lines(data)
            if len(complete_lines) > self.max_events:
                complete_lines = complete_lines[-self.max_events :]
                started_after_file_start = True
            self._truncated = started_after_file_start
            consumed, events = self._consume_lines(complete_lines)
            if consumed:
                self._last_ingest_at = datetime.now(timezone.utc)
            self._position = file_size
            self._tail_marker = self._read_tail_marker(log_file, file_size)
            self._persist(identity, file_size - len(self._pending), events, log_file)

        self._file_identity = identity
        self._initialized = True

    def _read_appended_lines(self, source: Path | None = None) -> None:
        with (source.open('rb') if source else self._open_log()) as log_file:
            log_file.seek(self._position)
            data = self._pending + log_file.read(MAX_BATCH_BYTES)
            self._position = log_file.tell()
            complete_lines = self._complete_lines(data)
            consumed, events = self._consume_lines(complete_lines)
            if consumed:
                self._last_ingest_at = datetime.now(timezone.utc)
            self._tail_marker = self._read_tail_marker(log_file, self._position)
            if self._file_identity is not None:
                self._persist(
                    self._file_identity, self._position - len(self._pending), events, log_file
                )

    def _catch_up_rotated_file(self) -> bool:
        if self.log_path is None or self._file_identity is None:
            return False
        try:
            for candidate in list(self.log_path.parent.iterdir())[:100]:
                if candidate == self.log_path or not candidate.is_file():
                    continue
                stat = candidate.stat()
                if (stat.st_dev, stat.st_ino) == self._file_identity:
                    if stat.st_size < self._position:
                        return False
                    with candidate.open('rb') as stream:
                        marker_size = self._checkpoint_marker_size if self._checkpoint_marker_hash else len(self._tail_marker)
                        start = self._position - marker_size
                        stream.seek(start)
                        marker = stream.read(marker_size)
                        valid = (hashlib.sha256(marker).digest() == self._checkpoint_marker_hash
                                 if self._checkpoint_marker_hash else marker == self._tail_marker)
                        if not valid:
                            return False
                        self._tail_marker = marker
                        self._checkpoint_marker_hash = None
                    while stat.st_size > self._position:
                        self._read_appended_lines(candidate)
                    return True
        except OSError:
            return False
        return False

    def _persist(
        self, identity: tuple[int, int], offset: int,
        events: list[RequestEvent], log_file: BinaryIO,
    ) -> None:
        if self.state_store is None or self.log_path is None:
            return
        marker = self._read_tail_marker(log_file, offset)
        self.state_store.ingest_log(
            self.log_path, identity[0], identity[1], offset, marker, events
        )

    def _read_recent_data(self, log_file: BinaryIO) -> tuple[bytes, bool]:
        position = log_file.tell()
        chunks: list[bytes] = []
        bytes_read = 0
        newline_count = 0

        while position > 0 and newline_count <= self.max_events and bytes_read < MAX_TAIL_BYTES:
            block_size = min(READ_BLOCK_SIZE, position)
            position -= block_size
            log_file.seek(position)
            block = log_file.read(block_size)
            chunks.append(block)
            bytes_read += len(block)
            newline_count += block.count(b'\n')

        data = b''.join(reversed(chunks))
        started_after_file_start = position > 0
        if started_after_file_start:
            first_newline = data.find(b'\n')
            data = data[first_newline + 1 :] if first_newline >= 0 else b''
        return data, started_after_file_start

    def _consume_lines(self, lines: list[bytes]) -> tuple[int, list[RequestEvent]]:
        consumed = 0
        accepted: list[RequestEvent] = []
        for line in lines:
            event = self.parser.parse(line)
            if event is None:
                continue
            consumed += 1
            match = self.application_matcher.match(event.uri, event.host)
            enriched = replace(
                event,
                application_id=match.application_id,
                application_name=match.application_name,
                normalized_path=self.path_normalizer.normalize(event.uri),
                use_for_popularity=not self.ignored_paths.matches(event.uri),
            )
            if len(self._events) == self.max_events:
                self._truncated = True
            if match.application_id is None:
                self._uncorrelated_events += 1
            self._events.append(enriched)
            accepted.append(enriched)
        return consumed, accepted

    @staticmethod
    def _split_complete_lines(data: bytes) -> tuple[list[bytes], bytes]:
        if not data:
            return [], b''
        parts = data.splitlines(keepends=True)
        pending = b''
        if parts and not parts[-1].endswith((b'\n', b'\r')):
            pending = parts.pop()
        return parts, pending

    def _complete_lines(self, data: bytes) -> list[bytes]:
        if self._discarding_long_line:
            boundary = data.find(b'\n')
            if boundary < 0:
                self._pending = b''
                return []
            data = data[boundary + 1:]
            self._discarding_long_line = False
        lines, self._pending = self._split_complete_lines(data)
        kept = []
        for line in lines:
            if len(line) > MAX_LINE_BYTES:
                self.parser.invalid_lines += 1
            else:
                kept.append(line)
        if len(self._pending) > MAX_LINE_BYTES:
            self._pending = b''
            self._discarding_long_line = True
            self.parser.invalid_lines += 1
        return kept

    def _tail_marker_matches(self, current_size: int) -> bool:
        if not self._initialized or not self._tail_marker or current_size < self._position:
            return self._initialized and not self._tail_marker
        marker_start = max(0, self._position - len(self._tail_marker))
        with self._open_log() as log_file:
            log_file.seek(marker_start)
            return log_file.read(len(self._tail_marker)) == self._tail_marker

    @staticmethod
    def _read_tail_marker(log_file: BinaryIO, position: int) -> bytes:
        marker_size = min(TAIL_MARKER_SIZE, position)
        log_file.seek(position - marker_size)
        return log_file.read(marker_size)

    def _open_log(self) -> BinaryIO:
        if self.log_path is None:
            raise FileNotFoundError
        return self.log_path.open('rb')

    def _reset_file_state(self) -> None:
        self._events.clear()
        self._initialized = False
        self._file_identity = None
        self._position = 0
        self._pending = b''
        self._discarding_long_line = False
        self._tail_marker = b''
        self._checkpoint_marker_hash = None
        self._checkpoint_marker_size = 0
        self._truncated = False

    def _snapshot(
        self,
        state: CollectionState,
        *,
        source_exists: bool | None,
        source_readable: bool | None,
    ) -> RepositorySnapshot:
        events = tuple(self._events)
        timestamps = [event.timestamp for event in events]
        if state == 'empty' and self.parser.invalid_lines and not self.parser.parsed_lines:
            state = 'invalid_format'
        last_event = max(timestamps) if timestamps else None
        freshness_seconds = max(0, (datetime.now(timezone.utc) - last_event).total_seconds()) if last_event else None
        diagnostic_state = state
        if state == 'available' and self._uncorrelated_events == self.parser.parsed_lines:
            diagnostic_state = 'correlation_unavailable'
        elif state == 'available' and freshness_seconds is not None and freshness_seconds > 300:
            diagnostic_state = 'no_recent_events'
        diagnostic = {
            'id': hashlib.sha256(str(self.log_path).encode()).hexdigest()[:12] if self.log_path else None,
            'state': diagnostic_state,
            'reason': diagnostic_state,
            'processed_events': self.parser.parsed_lines,
            'rejected_events': self.parser.invalid_lines,
            'uncorrelated_events': self._uncorrelated_events,
            'last_successful_read_at': self._last_successful_read_at,
            'last_event_at': last_event,
            'freshness_seconds': freshness_seconds,
            'metrics_available': {
                'requests': state in {'available', 'empty', 'partial'},
                'latency': any(event.request_time is not None for event in events),
            },
            'source_exists': source_exists,
            'source_readable': source_readable,
        }
        snapshot = RepositorySnapshot(
            events=events,
            state=state,
            invalid_lines=self.parser.invalid_lines,
            truncated=self._truncated,
            last_ingest_at=self._last_ingest_at,
            source_exists=source_exists,
            source_readable=source_readable,
            coverage_start=min(timestamps) if timestamps else None,
            coverage_end=max(timestamps) if timestamps else None,
            last_checked_at=datetime.now(timezone.utc),
            source_states=(state,),
            source_diagnostics=(diagnostic,),
        )
        self._latest_snapshot = snapshot
        return snapshot


class MultiNginxAccessLogRepository:
    """Shared view of independently checkpointed Nginx JSON access logs."""

    def __init__(self, repositories: list[NginxAccessLogRepository], max_events: int) -> None:
        self.repositories = repositories
        self.max_events = max_events
        self._lock = RLock()
        self._latest_snapshot: RepositorySnapshot | None = None

    def refresh(self) -> RepositorySnapshot:
        with self._lock:
            self._latest_snapshot = self._combine([item.refresh() for item in self.repositories])
            return self._latest_snapshot

    def current(self) -> RepositorySnapshot:
        with self._lock:
            return self._latest_snapshot or RepositorySnapshot((), 'pending', 0, False)

    def _combine(self, snapshots: list[RepositorySnapshot]) -> RepositorySnapshot:
        if not snapshots:
            return RepositorySnapshot((), 'not_configured', 0, False)
        healthy = [item for item in snapshots if item.telemetry_active]
        if len(healthy) == len(snapshots):
            state: CollectionState = 'available' if any(item.events for item in snapshots) else 'empty'
        elif healthy:
            state = 'partial'
        else:
            state = next((name for name in ('storage_error', 'inaccessible', 'missing', 'invalid_format', 'not_configured', 'disabled')
                          if any(item.state == name for item in snapshots)), 'not_configured')
        events = sorted((event for item in snapshots for event in item.events),
                        key=lambda event: event.timestamp)
        cut = len(events) > self.max_events
        events = events[-self.max_events:]
        starts = [item.coverage_start for item in snapshots if item.coverage_start]
        ends = [item.coverage_end for item in snapshots if item.coverage_end]
        ingests = [item.last_ingest_at for item in snapshots if item.last_ingest_at]
        checks = [item.last_checked_at for item in snapshots if item.last_checked_at]
        return RepositorySnapshot(
            tuple(events), state, sum(item.invalid_lines for item in snapshots),
            cut or state == 'partial' or any(item.truncated for item in snapshots),
            max(ingests, default=None),
            any(item.source_exists for item in snapshots),
            all(item.source_readable for item in snapshots),
            min(starts, default=None), max(ends, default=None),
            min(checks, default=None),
            tuple(item.state for item in snapshots),
            tuple(diagnostic for item in snapshots for diagnostic in item.source_diagnostics),
        )
