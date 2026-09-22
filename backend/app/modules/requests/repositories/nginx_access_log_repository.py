from collections import deque
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import BinaryIO, Literal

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
]
READ_BLOCK_SIZE = 64 * 1024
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

    @property
    def telemetry_active(self) -> bool:
        return self.state in {'available', 'empty'}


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
    ) -> None:
        self.enabled = enabled
        self.log_path = log_path
        self.max_events = max_events
        self.application_matcher = application_matcher
        self.parser = parser or NginxJsonLogParser()
        self.path_normalizer = path_normalizer or RequestPathNormalizer()
        self.ignored_paths = ignored_paths or IgnoredRequestPaths()
        self._events: deque[RequestEvent] = deque(maxlen=max_events)
        self._lock = RLock()
        self._initialized = False
        self._file_identity: tuple[int, int] | None = None
        self._position = 0
        self._pending = b''
        self._tail_marker = b''
        self._truncated = False
        self._last_ingest_at: datetime | None = None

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
            try:
                stat = self.log_path.stat()
                source_exists = True
                identity = (stat.st_dev, stat.st_ino)
                reset_required = (
                    not self._initialized
                    or identity != self._file_identity
                    or stat.st_size < self._position
                    or not self._tail_marker_matches(stat.st_size)
                )
                if reset_required:
                    self._reload_tail(identity)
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

            return self._snapshot(
                'available' if self._events else 'empty',
                source_exists=True,
                source_readable=True,
            )

    def _reload_tail(self, identity: tuple[int, int]) -> None:
        self._events.clear()
        self._pending = b''
        self._truncated = False

        with self._open_log() as log_file:
            log_file.seek(0, 2)
            file_size = log_file.tell()
            data, started_after_file_start = self._read_recent_data(log_file)
            complete_lines, self._pending = self._split_complete_lines(data)
            if len(complete_lines) > self.max_events:
                complete_lines = complete_lines[-self.max_events :]
                started_after_file_start = True
            self._truncated = started_after_file_start
            if self._consume_lines(complete_lines):
                self._last_ingest_at = datetime.now(timezone.utc)
            self._position = file_size
            self._tail_marker = self._read_tail_marker(log_file, file_size)

        self._file_identity = identity
        self._initialized = True

    def _read_appended_lines(self) -> None:
        with self._open_log() as log_file:
            log_file.seek(self._position)
            data = self._pending + log_file.read()
            self._position = log_file.tell()
            complete_lines, self._pending = self._split_complete_lines(data)
            if self._consume_lines(complete_lines):
                self._last_ingest_at = datetime.now(timezone.utc)
            self._tail_marker = self._read_tail_marker(log_file, self._position)

    def _read_recent_data(self, log_file: BinaryIO) -> tuple[bytes, bool]:
        position = log_file.tell()
        chunks: list[bytes] = []
        newline_count = 0

        while position > 0 and newline_count <= self.max_events:
            block_size = min(READ_BLOCK_SIZE, position)
            position -= block_size
            log_file.seek(position)
            block = log_file.read(block_size)
            chunks.append(block)
            newline_count += block.count(b'\n')

        data = b''.join(reversed(chunks))
        started_after_file_start = position > 0
        if started_after_file_start:
            first_newline = data.find(b'\n')
            data = data[first_newline + 1 :] if first_newline >= 0 else b''
        return data, started_after_file_start

    def _consume_lines(self, lines: list[bytes]) -> int:
        consumed = 0
        for line in lines:
            event = self.parser.parse(line)
            if event is None:
                continue
            consumed += 1
            if self.ignored_paths.matches(event.uri):
                continue
            match = self.application_matcher.match(event.uri)
            enriched = replace(
                event,
                application_id=match.application_id,
                application_name=match.application_name,
                normalized_path=self.path_normalizer.normalize(event.uri),
            )
            if len(self._events) == self.max_events:
                self._truncated = True
            self._events.append(enriched)
        return consumed

    @staticmethod
    def _split_complete_lines(data: bytes) -> tuple[list[bytes], bytes]:
        if not data:
            return [], b''
        parts = data.splitlines(keepends=True)
        pending = b''
        if parts and not parts[-1].endswith((b'\n', b'\r')):
            pending = parts.pop()
        return parts, pending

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
        self._tail_marker = b''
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
        return RepositorySnapshot(
            events=events,
            state=state,
            invalid_lines=self.parser.invalid_lines,
            truncated=self._truncated,
            last_ingest_at=self._last_ingest_at,
            source_exists=source_exists,
            source_readable=source_readable,
            coverage_start=min(timestamps) if timestamps else None,
            coverage_end=max(timestamps) if timestamps else None,
        )
