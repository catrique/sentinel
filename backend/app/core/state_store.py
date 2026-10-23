"""Durable, privacy-safe aggregates and technical collection checkpoints."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import threading
import time
import uuid
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from app.modules.requests.entities.request_event import RequestEvent
from app.modules.requests.services.usage_classification import is_popularity_request
from app.core.reporting_time import local_day, today as reporting_today

logger = logging.getLogger(__name__)


class StateStore:
    """SQLite store. Persist aggregates and source offsets, never raw telemetry."""

    MIGRATIONS = (
        (
            "CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS log_checkpoints (path TEXT PRIMARY KEY, device INTEGER NOT NULL, inode INTEGER NOT NULL, offset INTEGER NOT NULL, marker BLOB NOT NULL, updated_at TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS daily_traffic (application_id TEXT NOT NULL, day TEXT NOT NULL, raw_requests INTEGER NOT NULL DEFAULT 0, popularity_requests INTEGER NOT NULL DEFAULT 0, http_4xx INTEGER NOT NULL DEFAULT 0, http_5xx INTEGER NOT NULL DEFAULT 0, latency_total_ms REAL NOT NULL DEFAULT 0, latency_count INTEGER NOT NULL DEFAULT 0, last_access_at TEXT, PRIMARY KEY (application_id, day))",
            "CREATE TABLE IF NOT EXISTS availability_events (id INTEGER PRIMARY KEY, application_id TEXT NOT NULL, status TEXT NOT NULL, observed_at TEXT NOT NULL)",
            "CREATE INDEX IF NOT EXISTS availability_application_time ON availability_events(application_id, observed_at DESC)",
            "CREATE TABLE IF NOT EXISTS remote_hosts (host_id TEXT PRIMARY KEY, hostname TEXT NOT NULL, observed_at TEXT NOT NULL, received_at TEXT NOT NULL, payload TEXT NOT NULL)",
        ),
        (
            "CREATE TABLE IF NOT EXISTS hourly_traffic (application_id TEXT NOT NULL, hour TEXT NOT NULL, raw_requests INTEGER NOT NULL DEFAULT 0, popularity_requests INTEGER NOT NULL DEFAULT 0, http_4xx INTEGER NOT NULL DEFAULT 0, http_5xx INTEGER NOT NULL DEFAULT 0, latency_total_ms REAL NOT NULL DEFAULT 0, latency_count INTEGER NOT NULL DEFAULT 0, last_access_at TEXT, PRIMARY KEY (application_id, hour))",
            "CREATE TABLE IF NOT EXISTS metric_aggregates (scope TEXT NOT NULL, metric TEXT NOT NULL, period_start TEXT NOT NULL, granularity TEXT NOT NULL, total REAL NOT NULL DEFAULT 0, sample_count INTEGER NOT NULL DEFAULT 0, minimum REAL, maximum REAL, last_value REAL, PRIMARY KEY (scope, metric, period_start, granularity))",
            "CREATE TABLE IF NOT EXISTS availability_incidents (id INTEGER PRIMARY KEY, application_id TEXT NOT NULL, started_at TEXT NOT NULL, recovered_at TEXT, duration_seconds REAL)",
            "CREATE INDEX IF NOT EXISTS availability_incidents_time ON availability_incidents(started_at DESC)",
        ),
        ("ALTER TABLE log_checkpoints ADD COLUMN marker_size INTEGER NOT NULL DEFAULT 0",),
        (
            "ALTER TABLE hourly_traffic ADD COLUMN local_day TEXT",
            "CREATE INDEX IF NOT EXISTS hourly_traffic_local_day ON hourly_traffic(local_day, application_id)",
            "CREATE INDEX IF NOT EXISTS hourly_traffic_application_local_day ON hourly_traffic(application_id, local_day)",
        ),
    )

    def __init__(self, path: Path, retention_days: int = 365, hourly_retention_days: int = 90) -> None:
        self.path = path
        self.retention_days = max(1, retention_days)
        self.hourly_retention_days = max(1, min(hourly_retention_days, self.retention_days))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._last_prune = 0.0
        self._migrate()
        self._restrict_permissions()
        self.prune()
        self._last_prune = time.monotonic()

    def prune_if_due(self) -> None:
        now = time.monotonic()
        if now - self._last_prune < 3600:
            return
        with self._lock:
            if now - self._last_prune >= 3600:
                self.prune()
                self._last_prune = now

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=5)
        try:
            connection.execute('PRAGMA busy_timeout=5000')
            self._restrict_permissions()
            with connection:
                yield connection
        finally:
            connection.close()

    def _restrict_permissions(self) -> None:
        if os.name == 'nt':
            return
        for path in (self.path, Path(str(self.path) + '-wal'), Path(str(self.path) + '-shm')):
            try:
                if path.exists():
                    path.chmod(0o600)
            except OSError as error:
                logger.warning('Could not restrict SQLite file permissions for %s: %s', path, type(error).__name__)

    def _migrate(self) -> None:
        with self._lock:
            connection = sqlite3.connect(self.path, timeout=5)
            try:
                connection.execute('PRAGMA journal_mode=WAL')
                connection.execute('PRAGMA synchronous=FULL')
                connection.execute('PRAGMA busy_timeout=5000')
                connection.execute('CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)')
                applied = {row[0] for row in connection.execute('SELECT version FROM schema_migrations')}
                for version, statements in enumerate(self.MIGRATIONS, start=1):
                    if version in applied:
                        continue
                    connection.execute('BEGIN IMMEDIATE')
                    try:
                        for statement in statements:
                            connection.execute(statement)
                        if version == 2:
                            self._migrate_remote_payloads(connection)
                        if version == 3:
                            # Previous checkpoints stored up to 128 literal log bytes.
                            # Hash them inside the migration transaction and retain
                            # their length so restart verification stays exact.
                            rows = connection.execute('SELECT path, marker FROM log_checkpoints').fetchall()
                            for path, marker in rows:
                                raw = bytes(marker)
                                connection.execute(
                                    'UPDATE log_checkpoints SET marker=?, marker_size=? WHERE path=?',
                                    (hashlib.sha256(raw).digest(), len(raw), path),
                                )
                        if version == 4:
                            rows = connection.execute('SELECT application_id, hour FROM hourly_traffic').fetchall()
                            connection.executemany(
                                'UPDATE hourly_traffic SET local_day=? WHERE application_id=? AND hour=?',
                                ((local_day(datetime.fromisoformat(hour)), app_id, hour)
                                 for app_id, hour in rows),
                            )
                        connection.execute('INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)',
                                           (version, datetime.now(timezone.utc).isoformat()))
                        connection.commit()
                    except Exception:
                        connection.rollback()
                        raise
            finally:
                connection.close()

    @staticmethod
    def _safe_remote_payload(payload: dict) -> dict:
        """Allow only aggregate values and minimal identity; reject raw detail fields."""
        system_keys = {'sampled_at', 'cpu_percent', 'memory_percent', 'memory_used_bytes',
                       'memory_total_bytes', 'disk_percent', 'disk_used_bytes', 'disk_total_bytes',
                       'uptime_seconds'}
        app_keys = {'id', 'display_name', 'name', 'type', 'overall_status', 'status',
                    'runtime_status', 'http_telemetry_status', 'monitoring_coverage',
                    'requests_today', 'requests_7d', 'requests_30d', 'errors_5xx', 'p95',
                    'restarts', 'last_access_at', 'cpu', 'ram'}
        mysql_keys = {'status', 'sampled_at', 'uptime_seconds', 'queries_per_second',
                      'connections_current', 'connections_max', 'cpu_percent', 'memory_bytes',
                      'activity'}
        collector_states = {'available', 'unavailable', 'disabled', 'stale', 'online', 'offline',
                            'degraded', 'unknown', 'not_detected', 'missing', 'permission_denied',
                            'partial', 'error'}
        allowed_top = {'observed_at', 'system', 'applications', 'mysql', 'collectors'}
        safe = {key: value for key, value in payload.items() if key in allowed_top}
        safe['system'] = {key: value for key, value in (payload.get('system') or {}).items()
                          if key in system_keys and isinstance(value, (str, int, float, bool, type(None)))}
        safe['applications'] = [
            {key: value for key, value in item.items() if key in app_keys and
             isinstance(value, (str, int, float, bool, type(None)))}
            for item in payload.get('applications', []) if isinstance(item, dict)
        ]
        safe['mysql'] = {key: value for key, value in (payload.get('mysql') or {}).items()
                         if key in mysql_keys and isinstance(value, (str, int, float, bool, type(None)))}
        safe['collectors'] = {
            str(key): (value if isinstance(value, str) and value in collector_states else
                       {str(k): v for k, v in value.items()
                        if (k == 'state' and v in collector_states) or
                        (k == 'interval_seconds' and isinstance(v, (int, float)) and not isinstance(v, bool))})
            for key, value in (payload.get('collectors') or {}).items()
            if str(key) in {'host', 'processes', 'nginx_config', 'nginx_log', 'mysql_summary', 'mysql_ranking'}
            and (isinstance(value, (str, dict)) and (not isinstance(value, str) or value in collector_states))
        }
        return safe

    def _migrate_remote_payloads(self, connection: sqlite3.Connection) -> None:
        columns = {row[1] for row in connection.execute('PRAGMA table_info(remote_hosts)')}
        if 'payload' not in columns:
            return
        rows = connection.execute('SELECT host_id, hostname, observed_at, received_at, payload FROM remote_hosts').fetchall()
        connection.execute('ALTER TABLE remote_hosts RENAME TO remote_hosts_legacy')
        connection.execute('CREATE TABLE remote_hosts (host_id TEXT PRIMARY KEY, hostname TEXT NOT NULL, observed_at TEXT NOT NULL, received_at TEXT NOT NULL, payload TEXT NOT NULL)')
        for host_id, hostname, observed_at, received_at, serialized in rows:
            try:
                payload = json.loads(serialized)
            except (TypeError, json.JSONDecodeError):
                payload = {}
            safe = self._safe_remote_payload(payload if isinstance(payload, dict) else {})
            connection.execute('INSERT INTO remote_hosts VALUES (?, ?, ?, ?, ?)',
                               (host_id, hostname, observed_at, received_at, json.dumps(safe)))
        connection.execute('DROP TABLE remote_hosts_legacy')

    def host_id(self) -> str:
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT value FROM metadata WHERE key='host_id'").fetchone()
            if row:
                return row[0]
            value = str(uuid.uuid4())
            connection.execute("INSERT INTO metadata(key, value) VALUES ('host_id', ?)", (value,))
            return value

    def checkpoint(self, path: Path) -> tuple[int, int, int, bytes, int] | None:
        with self._lock, self._connect() as connection:
            row = connection.execute('SELECT device, inode, offset, marker, marker_size FROM log_checkpoints WHERE path=?',
                                     (str(path),)).fetchone()
            return (int(row[0]), int(row[1]), int(row[2]), bytes(row[3]), int(row[4])) if row else None

    def ingest_log(self, path: Path, device: int, inode: int, offset: int, marker: bytes,
                   events: list[RequestEvent]) -> None:
        self.prune_if_due()
        groups: dict[tuple[str, str], dict] = defaultdict(lambda: {'raw': 0, 'popular': 0, '4xx': 0, '5xx': 0,
            'latency': 0.0, 'count': 0, 'last': None})
        hours: dict[tuple[str, str], dict] = defaultdict(lambda: {'raw': 0, 'popular': 0, '4xx': 0, '5xx': 0,
            'latency': 0.0, 'count': 0, 'last': None})
        for event in events:
            if not event.application_id:
                continue
            stamp_dt = event.timestamp.astimezone(timezone.utc)
            stamp = stamp_dt.isoformat()
            values = (event.application_id, stamp_dt.date().isoformat(), stamp_dt.replace(minute=0, second=0, microsecond=0).isoformat())
            for target, key in ((groups, values[:2]), (hours, (values[0], values[2]))):
                item = target[key]
                if target is hours:
                    item['local_day'] = local_day(stamp_dt)
                item['raw'] += 1
                item['popular'] += int(is_popularity_request(event))
                item['4xx'] += int(400 <= event.status < 500)
                item['5xx'] += int(500 <= event.status < 600)
                if event.request_time is not None:
                    item['latency'] += event.request_time * 1000
                    item['count'] += 1
                item['last'] = max(item['last'] or stamp, stamp)
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as connection:
            for table, values in (('daily_traffic', groups), ('hourly_traffic', hours)):
                period_column = 'day' if table == 'daily_traffic' else 'hour'
                for (application_id, period), item in values.items():
                    local_column = ', local_day' if table == 'hourly_traffic' else ''
                    local_value = ', ?' if table == 'hourly_traffic' else ''
                    connection.execute(f'''INSERT INTO {table} (application_id, {period_column}, raw_requests,
                        popularity_requests, http_4xx, http_5xx, latency_total_ms, latency_count, last_access_at{local_column})
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?{local_value}) ON CONFLICT(application_id, {period_column}) DO UPDATE SET
                        raw_requests=raw_requests+excluded.raw_requests,
                        popularity_requests=popularity_requests+excluded.popularity_requests,
                        http_4xx=http_4xx+excluded.http_4xx, http_5xx=http_5xx+excluded.http_5xx,
                        latency_total_ms=latency_total_ms+excluded.latency_total_ms,
                        latency_count=latency_count+excluded.latency_count,
                        last_access_at=MAX(COALESCE(last_access_at, ''), excluded.last_access_at)''',
                        (application_id, period, item['raw'], item['popular'], item['4xx'], item['5xx'],
                         item['latency'], item['count'], item['last']) +
                        ((item['local_day'],) if table == 'hourly_traffic' else ()))
            connection.execute('''INSERT INTO log_checkpoints(path, device, inode, offset, marker, marker_size, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(path) DO UPDATE SET device=excluded.device,
                inode=excluded.inode, offset=excluded.offset, marker=excluded.marker,
                marker_size=excluded.marker_size, updated_at=excluded.updated_at''',
                (str(path), device, inode, offset, hashlib.sha256(marker).digest(), len(marker), now))

    def daily(self, application_id: str, days: int = 7) -> list[dict]:
        start = (datetime.fromisoformat(reporting_today()).date() - timedelta(days=days - 1)).isoformat()
        with self._lock, self._connect() as connection:
            rows = connection.execute('''SELECT local_day, SUM(raw_requests), SUM(popularity_requests),
                SUM(http_4xx), SUM(http_5xx), SUM(latency_total_ms), SUM(latency_count),
                MAX(last_access_at) FROM hourly_traffic WHERE application_id=? AND local_day>=?
                GROUP BY local_day ORDER BY local_day''', (application_id, start)).fetchall()
        return [dict(zip(('day', 'raw_requests', 'popularity_requests', 'http_4xx', 'http_5xx',
                          'latency_total_ms', 'latency_count', 'last_access_at'), row)) for row in rows]

    def daily_totals(self, days: int = 30, application_ids: set[str] | None = None) -> list[dict]:
        if application_ids is not None and not application_ids:
            return []
        start = (datetime.fromisoformat(reporting_today()).date() - timedelta(days=days - 1)).isoformat()
        with self._lock, self._connect() as connection:
            if application_ids is not None:
                rows = connection.execute('''SELECT local_day, application_id,
                    SUM(popularity_requests), SUM(raw_requests), SUM(http_5xx), SUM(http_4xx)
                    FROM hourly_traffic WHERE local_day>=? AND application_id<>''
                    GROUP BY local_day, application_id ORDER BY local_day''', (start,)).fetchall()
                grouped: dict[str, dict] = {}
                for day, application_id, requests, raw, errors_5xx, errors_4xx in rows:
                    if application_id not in application_ids:
                        continue
                    item = grouped.setdefault(day, dict(day=day, requests=0, raw_requests=0,
                                                        errors_5xx=0, errors_4xx=0))
                    item['requests'] += requests
                    item['raw_requests'] += raw
                    item['errors_5xx'] += errors_5xx
                    item['errors_4xx'] += errors_4xx
                return list(grouped.values())
            rows = connection.execute('''SELECT local_day, SUM(popularity_requests), SUM(raw_requests),
                SUM(http_5xx), SUM(http_4xx) FROM hourly_traffic
                WHERE local_day>=? AND application_id<>'' GROUP BY local_day ORDER BY local_day''',
                (start,)).fetchall()
        return [dict(day=row[0], requests=row[1], raw_requests=row[2], errors_5xx=row[3], errors_4xx=row[4])
                for row in rows]

    def application_totals(self, days: int = 30) -> list[dict]:
        start = (datetime.fromisoformat(reporting_today()).date() - timedelta(days=days - 1)).isoformat()
        with self._lock, self._connect() as connection:
            rows = connection.execute('''SELECT application_id, SUM(popularity_requests),
                SUM(raw_requests), SUM(http_5xx) FROM hourly_traffic
                WHERE local_day>=? AND application_id<>''
                GROUP BY application_id ORDER BY SUM(popularity_requests) DESC''', (start,)).fetchall()
        return [dict(application_id=r[0], requests=r[1], raw_requests=r[2], errors_5xx=r[3]) for r in rows]

    def traffic_coverage_periods(self, application_ids: set[str] | None = None) -> dict[str, dict]:
        report_day = datetime.fromisoformat(reporting_today()).date()
        earliest = (report_day - timedelta(days=29)).isoformat()
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT local_day, application_id, MIN(hour), MAX(last_access_at) FROM hourly_traffic "
                "WHERE local_day>=? AND application_id<>'' GROUP BY local_day, application_id",
                (earliest,),
            ).fetchall()
        periods = {}
        for label, days in (('today', 1), ('7d', 7), ('30d', 30)):
            start = (report_day - timedelta(days=days - 1)).isoformat()
            selected = [(first, last) for day, app_id, first, last in rows
                        if day >= start and (application_ids is None or app_id in application_ids)]
            periods[label] = {
                'period_start_local': start,
                'first_observed_hour': min((first for first, _ in selected), default=None),
                'last_access_at': max((last for _, last in selected if last), default=None),
                'partial': True,
            }
        return periods

    def last_access(self, application_id: str) -> datetime | None:
        with self._lock, self._connect() as connection:
            row = connection.execute('SELECT MAX(last_access_at) FROM daily_traffic WHERE application_id=?',
                                     (application_id,)).fetchone()
        return datetime.fromisoformat(row[0]) if row and row[0] else None

    def record_metric(self, scope: str, metrics: dict[str, float | int | None], observed_at: datetime) -> None:
        """Fold samples into hourly and daily aggregates; never retain individual samples."""
        self.prune_if_due()
        stamp = observed_at.astimezone(timezone.utc)
        periods = ((stamp.replace(minute=0, second=0, microsecond=0).isoformat(), 'hour'),
                   (stamp.date().isoformat(), 'day'))
        with self._lock, self._connect() as connection:
            for name, value in metrics.items():
                if value is None:
                    continue
                number = float(value)
                for period, granularity in periods:
                    connection.execute('''INSERT INTO metric_aggregates(scope, metric, period_start, granularity,
                        total, sample_count, minimum, maximum, last_value) VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?)
                        ON CONFLICT(scope, metric, period_start, granularity) DO UPDATE SET
                        total=total+excluded.total, sample_count=sample_count+1,
                        minimum=MIN(minimum, excluded.minimum), maximum=MAX(maximum, excluded.maximum),
                        last_value=excluded.last_value''', (scope, name, period, granularity, number, number, number, number))

    def metric_history(self, scope: str, metric: str, days: int = 30, granularity: str = 'day') -> list[dict]:
        start = ((datetime.now(timezone.utc) - timedelta(days=days - 1)).date().isoformat()
                 if granularity == 'day' else
                 (datetime.now(timezone.utc) - timedelta(days=days)).replace(minute=0, second=0, microsecond=0).isoformat())
        with self._lock, self._connect() as connection:
            rows = connection.execute('''SELECT period_start, total, sample_count, minimum, maximum, last_value
                FROM metric_aggregates WHERE scope=? AND metric=? AND granularity=? AND period_start>=?
                ORDER BY period_start''', (scope, metric, granularity, start)).fetchall()
        return [dict(period_start=r[0], average=r[1]/r[2], samples=r[2], minimum=r[3], maximum=r[4], last=r[5])
                for r in rows]

    def record_availability(self, application_id: str, status: str) -> None:
        self.prune_if_due()
        if status not in {'online', 'offline', 'degraded', 'unknown'}:
            raise ValueError('Invalid availability state')
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as connection:
            previous = connection.execute('SELECT status, observed_at FROM availability_events WHERE application_id=? ORDER BY id DESC LIMIT 1', (application_id,)).fetchone()
            if previous is None or previous[0] != status:
                connection.execute('INSERT INTO availability_events(application_id, status, observed_at) VALUES (?, ?, ?)',
                                   (application_id, status, now))
            # Unknown breaks observation continuity. Only directly observed offline periods count as incidents.
            if status == 'offline' and previous and previous[0] in {'online', 'degraded'}:
                connection.execute('INSERT INTO availability_incidents(application_id, started_at) VALUES (?, ?)', (application_id, now))
            elif status == 'online' and previous and previous[0] == 'offline':
                incident = connection.execute('SELECT id, started_at FROM availability_incidents WHERE application_id=? AND recovered_at IS NULL ORDER BY id DESC LIMIT 1', (application_id,)).fetchone()
                if incident:
                    started = datetime.fromisoformat(incident[1])
                    duration = max(0.0, (datetime.fromisoformat(now) - started).total_seconds())
                    connection.execute('UPDATE availability_incidents SET recovered_at=?, duration_seconds=? WHERE id=?', (now, duration, incident[0]))
            elif status == 'unknown' and previous and previous[0] == 'offline':
                connection.execute('UPDATE availability_incidents SET recovered_at=?, duration_seconds=NULL WHERE application_id=? AND recovered_at IS NULL', (now, application_id))

    def availability(self, application_id: str, limit: int = 50) -> list[dict]:
        with self._lock, self._connect() as connection:
            rows = connection.execute('SELECT status, observed_at FROM availability_events WHERE application_id=? ORDER BY id DESC LIMIT ?', (application_id, limit)).fetchall()
        return [{'status': status, 'observed_at': observed_at} for status, observed_at in rows]

    def incidents(self, days: int = 30) -> list[dict]:
        start = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        with self._lock, self._connect() as connection:
            rows = connection.execute('SELECT application_id, started_at, recovered_at, duration_seconds FROM availability_incidents WHERE started_at>=? ORDER BY started_at DESC', (start,)).fetchall()
        return [dict(application_id=r[0], started_at=r[1], recovered_at=r[2], duration_seconds=r[3]) for r in rows]

    def prune(self) -> None:
        day_cutoff = (datetime.now(timezone.utc).date() - timedelta(days=self.retention_days)).isoformat()
        hour_cutoff = (datetime.now(timezone.utc) - timedelta(days=self.hourly_retention_days)).isoformat()
        event_cutoff = (datetime.now(timezone.utc) - timedelta(days=self.retention_days)).isoformat()
        with self._lock, self._connect() as connection:
            connection.execute('DELETE FROM daily_traffic WHERE day < ?', (day_cutoff,))
            connection.execute('DELETE FROM hourly_traffic WHERE hour < ?', (hour_cutoff,))
            connection.execute('DELETE FROM metric_aggregates WHERE (granularity="day" AND period_start < ?) OR (granularity="hour" AND period_start < ?)', (day_cutoff, hour_cutoff))
            connection.execute('DELETE FROM availability_events WHERE observed_at < ?', (event_cutoff,))
            connection.execute('DELETE FROM availability_incidents WHERE started_at < ? AND recovered_at IS NOT NULL', (event_cutoff,))

    def backup_to(self, destination: Path) -> Path:
        """Create a transactionally consistent SQLite backup, including WAL contents."""
        destination = destination.expanduser()
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + '.tmp')
        temporary.unlink(missing_ok=True)
        with self._lock:
            source = sqlite3.connect(self.path, timeout=5)
            target = sqlite3.connect(temporary)
            try:
                source.backup(target)
                integrity = target.execute('PRAGMA integrity_check').fetchone()
                if not integrity or integrity[0] != 'ok':
                    raise sqlite3.DatabaseError('SQLite backup integrity check failed')
                target.commit()
            finally:
                target.close()
                source.close()
        temporary.replace(destination)
        if os.name != 'nt':
            destination.chmod(0o600)
        return destination

    def put_remote_host(self, host_id: str, hostname: str, observed_at: str, payload: dict) -> None:
        received_at = datetime.now(timezone.utc).isoformat()
        safe = self._safe_remote_payload(payload)
        with self._lock, self._connect() as connection:
            connection.execute('''INSERT INTO remote_hosts(host_id, hostname, observed_at, received_at, payload)
                VALUES (?, ?, ?, ?, ?) ON CONFLICT(host_id) DO UPDATE SET hostname=excluded.hostname,
                observed_at=excluded.observed_at, received_at=excluded.received_at, payload=excluded.payload
                WHERE excluded.observed_at >= remote_hosts.observed_at''',
                (host_id, hostname, observed_at, received_at, json.dumps(safe)))

    def remote_hosts(self) -> list[dict]:
        with self._lock, self._connect() as connection:
            rows = connection.execute('SELECT host_id, hostname, observed_at, received_at, payload FROM remote_hosts').fetchall()
        return [dict(host_id=r[0], hostname=r[1], observed_at=r[2], received_at=r[3], payload=json.loads(r[4])) for r in rows]
