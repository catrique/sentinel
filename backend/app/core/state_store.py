"""Small durable state for daily aggregates and source checkpoints.

No HTTP request body, path, address or raw log line is stored here.
"""

from __future__ import annotations

import ipaddress
import json
import sqlite3
import threading
import uuid
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from app.modules.requests.entities.request_event import RequestEvent


def is_popularity_request(event: RequestEvent) -> bool:
    path = event.uri.split('?', 1)[0].rstrip('/').lower()
    if path in {'/health', '/api/health', '/status', '/api/status', '/metrics', '/api/metrics'}:
        return False
    if path.startswith(('/sentinel/', '/sentinel-api/')) or path in {'/sentinel', '/sentinel-api'}:
        return False
    if path.endswith(('/health', '/healthz', '/ready', '/readiness', '/liveness')):
        return False
    if event.remote_addr:
        try:
            address = ipaddress.ip_address(event.remote_addr)
        except ValueError:
            return False
        if not address.is_global:
            return False
    return True


class StateStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._connect() as connection:
            connection.executescript('''
                CREATE TABLE IF NOT EXISTS metadata (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS log_checkpoints (
                    path TEXT PRIMARY KEY, device INTEGER NOT NULL, inode INTEGER NOT NULL,
                    offset INTEGER NOT NULL, marker BLOB NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS daily_traffic (
                    application_id TEXT NOT NULL, day TEXT NOT NULL,
                    raw_requests INTEGER NOT NULL DEFAULT 0,
                    popularity_requests INTEGER NOT NULL DEFAULT 0,
                    http_4xx INTEGER NOT NULL DEFAULT 0,
                    http_5xx INTEGER NOT NULL DEFAULT 0,
                    latency_total_ms REAL NOT NULL DEFAULT 0,
                    latency_count INTEGER NOT NULL DEFAULT 0,
                    last_access_at TEXT,
                    PRIMARY KEY (application_id, day)
                );
                CREATE TABLE IF NOT EXISTS availability_events (
                    id INTEGER PRIMARY KEY, application_id TEXT NOT NULL,
                    status TEXT NOT NULL, observed_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS availability_application_time
                    ON availability_events(application_id, observed_at DESC);
                CREATE TABLE IF NOT EXISTS remote_hosts (
                    host_id TEXT PRIMARY KEY, hostname TEXT NOT NULL,
                    observed_at TEXT NOT NULL, received_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
            ''')

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=5)
        try:
            connection.execute('PRAGMA journal_mode=WAL')
            connection.execute('PRAGMA busy_timeout=5000')
            with connection:
                yield connection
        finally:
            connection.close()

    def host_id(self) -> str:
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT value FROM metadata WHERE key='host_id'").fetchone()
            if row:
                return row[0]
            value = str(uuid.uuid4())
            connection.execute("INSERT INTO metadata(key, value) VALUES ('host_id', ?)", (value,))
            return value

    def checkpoint(self, path: Path) -> tuple[int, int, int, bytes] | None:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                'SELECT device, inode, offset, marker FROM log_checkpoints WHERE path=?',
                (str(path),),
            ).fetchone()
            return (int(row[0]), int(row[1]), int(row[2]), bytes(row[3])) if row else None

    def ingest_log(
        self, path: Path, device: int, inode: int, offset: int,
        marker: bytes, events: list[RequestEvent],
    ) -> None:
        groups: dict[tuple[str, str], dict] = defaultdict(lambda: {
            'raw': 0, 'popular': 0, '4xx': 0, '5xx': 0,
            'latency': 0.0, 'count': 0, 'last': None,
        })
        for event in events:
            key = (event.application_id or '', event.timestamp.astimezone(timezone.utc).date().isoformat())
            item = groups[key]
            item['raw'] += 1
            item['popular'] += int(is_popularity_request(event))
            item['4xx'] += int(400 <= event.status < 500)
            item['5xx'] += int(500 <= event.status < 600)
            item['latency'] += event.request_time * 1000
            item['count'] += 1
            stamp = event.timestamp.isoformat()
            item['last'] = max(item['last'] or stamp, stamp)
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as connection:
            for (application_id, day), item in groups.items():
                connection.execute('''
                    INSERT INTO daily_traffic
                    (application_id, day, raw_requests, popularity_requests, http_4xx,
                     http_5xx, latency_total_ms, latency_count, last_access_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(application_id, day) DO UPDATE SET
                      raw_requests=raw_requests+excluded.raw_requests,
                      popularity_requests=popularity_requests+excluded.popularity_requests,
                      http_4xx=http_4xx+excluded.http_4xx,
                      http_5xx=http_5xx+excluded.http_5xx,
                      latency_total_ms=latency_total_ms+excluded.latency_total_ms,
                      latency_count=latency_count+excluded.latency_count,
                      last_access_at=MAX(COALESCE(last_access_at, ''), excluded.last_access_at)
                ''', (application_id, day, item['raw'], item['popular'], item['4xx'],
                      item['5xx'], item['latency'], item['count'], item['last']))
            connection.execute('''
                INSERT INTO log_checkpoints(path, device, inode, offset, marker, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET device=excluded.device,
                    inode=excluded.inode, offset=excluded.offset,
                    marker=excluded.marker, updated_at=excluded.updated_at
            ''', (str(path), device, inode, offset, marker, now))

    def daily(self, application_id: str, days: int = 7) -> list[dict]:
        start = (datetime.now(timezone.utc).date() - timedelta(days=days - 1)).isoformat()
        with self._lock, self._connect() as connection:
            rows = connection.execute('''
                SELECT day, raw_requests, popularity_requests, http_4xx, http_5xx,
                       latency_total_ms, latency_count, last_access_at
                FROM daily_traffic WHERE application_id=? AND day>=? ORDER BY day
            ''', (application_id, start)).fetchall()
        return [dict(zip(('day', 'raw_requests', 'popularity_requests', 'http_4xx',
                          'http_5xx', 'latency_total_ms', 'latency_count',
                          'last_access_at'), row)) for row in rows]

    def last_access(self, application_id: str) -> datetime | None:
        with self._lock, self._connect() as connection:
            row = connection.execute('''
                SELECT MAX(last_access_at) FROM daily_traffic WHERE application_id=?
            ''', (application_id,)).fetchone()
        return datetime.fromisoformat(row[0]) if row and row[0] else None

    def record_availability(self, application_id: str, status: str) -> None:
        with self._lock, self._connect() as connection:
            previous = connection.execute('''
                SELECT status FROM availability_events WHERE application_id=?
                ORDER BY id DESC LIMIT 1
            ''', (application_id,)).fetchone()
            if previous is None or previous[0] != status:
                connection.execute('''
                    INSERT INTO availability_events(application_id, status, observed_at)
                    VALUES (?, ?, ?)
                ''', (application_id, status, datetime.now(timezone.utc).isoformat()))

    def availability(self, application_id: str, limit: int = 50) -> list[dict]:
        with self._lock, self._connect() as connection:
            rows = connection.execute('''
                SELECT status, observed_at FROM availability_events
                WHERE application_id=? ORDER BY id DESC LIMIT ?
            ''', (application_id, limit)).fetchall()
        return [{'status': status, 'observed_at': observed_at} for status, observed_at in rows]

    def put_remote_host(self, host_id: str, hostname: str, observed_at: str, payload: dict) -> None:
        received_at = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as connection:
            connection.execute('''
                INSERT INTO remote_hosts(host_id, hostname, observed_at, received_at, payload)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(host_id) DO UPDATE SET
                  hostname=excluded.hostname, observed_at=excluded.observed_at,
                  received_at=excluded.received_at, payload=excluded.payload
                WHERE excluded.observed_at >= remote_hosts.observed_at
            ''', (host_id, hostname, observed_at, received_at, json.dumps(payload)))

    def remote_hosts(self) -> list[dict]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                'SELECT host_id, hostname, observed_at, received_at, payload FROM remote_hosts'
            ).fetchall()
        return [dict(host_id=row[0], hostname=row[1], observed_at=row[2],
                     received_at=row[3], payload=json.loads(row[4])) for row in rows]
