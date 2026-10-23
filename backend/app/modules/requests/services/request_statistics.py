from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from math import ceil, floor
from typing import Iterable

from app.core.reporting_time import REPORT_TIME_ZONE
from app.modules.requests.services.usage_classification import is_popularity_request
from app.modules.requests.entities.request_event import RequestEvent

PERIODS = {
    '15m': timedelta(minutes=15),
    '1h': timedelta(hours=1),
    '6h': timedelta(hours=6),
    '24h': timedelta(hours=24),
}
BUCKET_SECONDS = {'second': 1, 'minute': 60, 'hour': 3_600}


class RequestStatistics:
    @staticmethod
    def percentile(values: Iterable[float], percentile: float) -> float | None:
        ordered = sorted(values)
        if not ordered:
            return None
        if len(ordered) == 1:
            return ordered[0]
        rank = (len(ordered) - 1) * percentile
        lower = floor(rank)
        upper = ceil(rank)
        if lower == upper:
            return ordered[lower]
        weight = rank - lower
        return ordered[lower] * (1 - weight) + ordered[upper] * weight

    @classmethod
    def latency(cls, events: Iterable[RequestEvent]) -> dict[str, float | None]:
        latencies = [event.request_time * 1_000 for event in events if event.request_time is not None]
        if not latencies:
            return {
                'average_ms': None,
                'p50_ms': None,
                'p90_ms': None,
                'p95_ms': None,
                'p99_ms': None,
                'max_ms': None,
            }
        p50 = cls.percentile(latencies, 0.50)
        p90 = cls.percentile(latencies, 0.90)
        p95 = cls.percentile(latencies, 0.95)
        p99 = cls.percentile(latencies, 0.99)
        assert p50 is not None and p90 is not None and p95 is not None and p99 is not None
        return {
            'average_ms': cls._rounded(sum(latencies) / len(latencies)),
            'p50_ms': cls._rounded(p50),
            'p90_ms': cls._rounded(p90),
            'p95_ms': cls._rounded(p95),
            'p99_ms': cls._rounded(p99),
            'max_ms': cls._rounded(max(latencies)),
        }

    @staticmethod
    def unavailable_overview() -> dict:
        return {
            'requests': {
                'today': None,
                'last_hour': None,
                'last_minute': None,
                'last_second': None,
            },
            'unique_ips': None,
            'error_rate_percent': None,
            'latency': {
                'average_ms': None,
                'p50_ms': None,
                'p90_ms': None,
                'p95_ms': None,
                'p99_ms': None,
                'max_ms': None,
            },
            'status_groups': {},
            'status_codes': {},
            'top_ips': [],
            'top_applications': [],
        }

    @staticmethod
    def unavailable_application_telemetry() -> dict:
        return {
            'requests_today': None,
            'requests_last_hour': None,
            'unique_ips_today': None,
            'last_access_at': None,
            'last_access_ip': None,
            'latency': {
                'average_ms': None,
                'p50_ms': None,
                'p90_ms': None,
                'p95_ms': None,
                'p99_ms': None,
                'max_ms': None,
            },
            'status_4xx': None,
            'status_5xx': None,
            'error_rate_percent': None,
        }

    @classmethod
    def application_telemetry(
        cls,
        events: tuple[RequestEvent, ...],
        now: datetime | None = None,
    ) -> dict:
        now_utc, today_start = cls._time_boundaries(now)
        last_hour_start = now_utc - timedelta(hours=1)
        today_events: list[RequestEvent] = []
        requests_last_hour = 0
        unique_ips: set[str] = set()
        status_4xx = 0
        status_5xx = 0
        last_event: RequestEvent | None = None

        for event in events:
            if event.timestamp > now_utc:
                continue
            if last_event is None or event.timestamp > last_event.timestamp:
                last_event = event
            if event.timestamp >= last_hour_start:
                requests_last_hour += 1
            if event.timestamp < today_start:
                continue
            today_events.append(event)
            if event.remote_addr is not None:
                unique_ips.add(event.remote_addr)
            status_4xx += 400 <= event.status < 500
            status_5xx += 500 <= event.status < 600

        requests_today = len(today_events)
        return {
            'requests_today': requests_today,
            'requests_last_hour': requests_last_hour,
            'unique_ips_today': len(unique_ips),
            'last_access_at': last_event.timestamp if last_event else None,
            'last_access_ip': last_event.remote_addr if last_event else None,
            'latency': cls.latency(today_events),
            'status_4xx': status_4xx,
            'status_5xx': status_5xx,
            'error_rate_percent': cls._rate(
                status_4xx + status_5xx,
                requests_today,
            ),
        }

    @classmethod
    def overview(
        cls,
        events: tuple[RequestEvent, ...],
        now: datetime | None = None,
    ) -> dict:
        now_utc, today_start = cls._time_boundaries(now)
        today = tuple(
            event for event in events if today_start <= event.timestamp <= now_utc
        )
        statuses = Counter(event.status for event in today)
        status_groups = {
            '2xx': sum(count for status, count in statuses.items() if 200 <= status < 300),
            '3xx': sum(count for status, count in statuses.items() if 300 <= status < 400),
            '4xx': sum(count for status, count in statuses.items() if 400 <= status < 500),
            '5xx': sum(count for status, count in statuses.items() if 500 <= status < 600),
        }
        errors = status_groups['4xx'] + status_groups['5xx']

        return {
            'requests': {
                'today': len(today),
                'last_hour': cls._count_between(
                    events,
                    now_utc - timedelta(hours=1),
                    now_utc,
                ),
                'last_minute': cls._count_between(
                    events,
                    now_utc - timedelta(minutes=1),
                    now_utc,
                ),
                'last_second': cls._count_between(
                    events,
                    now_utc - timedelta(seconds=1),
                    now_utc,
                ),
            },
            'unique_ips': len(
                {event.remote_addr for event in today if event.remote_addr is not None}
            ),
            'error_rate_percent': cls._rate(errors, len(today)),
            'latency': cls.latency(today),
            'status_groups': status_groups,
            'status_codes': {str(status): count for status, count in sorted(statuses.items())},
            'top_ips': cls.top_ips(today),
            'top_applications': cls.top_applications(today),
        }

    @classmethod
    def timeseries(
        cls,
        events: tuple[RequestEvent, ...],
        period: str,
        bucket: str,
        now: datetime | None = None,
    ) -> list[dict]:
        now = now or datetime.now(timezone.utc)
        start = now - PERIODS[period]
        bucket_seconds = BUCKET_SECONDS[bucket]
        start_epoch = int(start.timestamp())
        first_epoch = start_epoch - (start_epoch % bucket_seconds)
        last_epoch = int(now.timestamp()) - (int(now.timestamp()) % bucket_seconds)
        grouped: dict[int, list[RequestEvent]] = defaultdict(list)

        for event in events:
            if start <= event.timestamp <= now:
                epoch = int(event.timestamp.timestamp())
                grouped[epoch - (epoch % bucket_seconds)].append(event)

        buckets = []
        for epoch in range(first_epoch, last_epoch + 1, bucket_seconds):
            bucket_events = grouped.get(epoch, [])
            latency = cls.latency(bucket_events)
            buckets.append(
                {
                    'timestamp': datetime.fromtimestamp(epoch, timezone.utc),
                    'requests': len(bucket_events),
                    'errors': sum(event.status >= 400 for event in bucket_events),
                    'average_latency_ms': latency['average_ms'],
                    'p95_latency_ms': latency['p95_ms'],
                }
            )
        return buckets

    @classmethod
    def recent(
        cls,
        events: tuple[RequestEvent, ...],
        *,
        application_id: str | None,
        method: str | None,
        status: int | None,
        ip: str | None,
        path: str | None,
        limit: int,
    ) -> list[dict]:
        method = method.upper() if method else None
        path_filter = path.casefold() if path else None
        filtered = (
            event
            for event in sorted(events, key=lambda item: item.timestamp, reverse=True)
            if (application_id is None or event.application_id == application_id)
            and (method is None or event.method == method)
            and (status is None or event.status == status)
            and (ip is None or event.remote_addr == ip)
            and (path_filter is None or path_filter in event.uri.casefold())
        )
        return [cls._recent_item(event) for event in list(filtered)[:limit]]

    @classmethod
    def endpoint_statistics(
        cls,
        events: tuple[RequestEvent, ...],
        *,
        period: str,
        application_id: str | None,
        limit: int,
        sort: str,
        now: datetime | None = None,
    ) -> list[dict]:
        grouped: dict[tuple[str | None, str, str, str], list[RequestEvent]] = defaultdict(list)
        for event in cls.for_period(events, period, now):
            if application_id is None or event.application_id == application_id:
                grouped[
                    (
                        event.application_id,
                        event.application_name,
                        event.method,
                        event.normalized_path,
                    )
                ].append(event)

        items = []
        for (app_id, app_name, method, endpoint), group in grouped.items():
            latency = cls.latency(group)
            client_errors = sum(400 <= event.status < 500 for event in group)
            server_errors = sum(500 <= event.status < 600 for event in group)
            items.append(
                {
                    'application_id': app_id,
                    'application_name': app_name,
                    'method': method,
                    'endpoint': endpoint,
                    'requests': len(group),
                    **latency,
                    'client_errors': client_errors,
                    'server_errors': server_errors,
                    'error_rate_percent': cls._rate(client_errors + server_errors, len(group)),
                }
            )

        sort_key = {
            'requests': lambda item: (item['requests'], item['p95_ms'] or -1),
            'p95': lambda item: (item['p95_ms'] or -1, item['requests']),
            'errors': lambda item: (
                item['client_errors'] + item['server_errors'],
                item['requests'],
            ),
        }[sort]
        return sorted(items, key=sort_key, reverse=True)[:limit]

    @classmethod
    def errors(
        cls,
        events: tuple[RequestEvent, ...],
        *,
        period: str,
        application_id: str | None,
        limit: int,
        now: datetime | None = None,
    ) -> list[dict]:
        grouped: dict[tuple[str | None, str, str, str, int], list[RequestEvent]] = defaultdict(list)
        for event in cls.for_period(events, period, now):
            if event.status < 400:
                continue
            if application_id is None or event.application_id == application_id:
                grouped[
                    (
                        event.application_id,
                        event.application_name,
                        event.method,
                        event.normalized_path,
                        event.status,
                    )
                ].append(event)

        items = []
        for (app_id, app_name, method, endpoint, status), group in grouped.items():
            items.append(
                {
                    'application_id': app_id,
                    'application_name': app_name,
                    'method': method,
                    'endpoint': endpoint,
                    'status': status,
                    'count': len(group),
                    'last_seen': max(event.timestamp for event in group),
                    'average_latency_ms': cls.latency(group)['average_ms'],
                }
            )
        return sorted(
            items,
            key=lambda item: (item['count'], item['last_seen']),
            reverse=True,
        )[:limit]

    @classmethod
    def top_ips(cls, events: tuple[RequestEvent, ...]) -> list[dict]:
        grouped: dict[str, list[RequestEvent]] = defaultdict(list)
        for event in events:
            if event.remote_addr is not None:
                grouped[event.remote_addr].append(event)
        items = [
            {
                'ip': ip,
                'requests': len(group),
                'client_errors': sum(400 <= event.status < 500 for event in group),
                'server_errors': sum(500 <= event.status < 600 for event in group),
                'last_seen': max(event.timestamp for event in group),
            }
            for ip, group in grouped.items()
        ]
        return sorted(items, key=lambda item: item['requests'], reverse=True)[:10]

    @classmethod
    def top_applications(cls, events: tuple[RequestEvent, ...]) -> list[dict]:
        grouped: dict[tuple[str | None, str], list[RequestEvent]] = defaultdict(list)
        for event in events:
            if not event.application_id or not is_popularity_request(event):
                continue
            grouped[(event.application_id, event.application_name)].append(event)
        items = []
        for (application_id, application_name), group in grouped.items():
            client_errors = sum(400 <= event.status < 500 for event in group)
            server_errors = sum(500 <= event.status < 600 for event in group)
            items.append(
                {
                    'application_id': application_id,
                    'application_name': application_name,
                    'requests': len(group),
                    'p95_ms': cls.latency(group)['p95_ms'],
                    'client_errors': client_errors,
                    'server_errors': server_errors,
                    'error_rate_percent': cls._rate(client_errors + server_errors, len(group)),
                }
            )
        return sorted(items, key=lambda item: item['requests'], reverse=True)[:10]

    @staticmethod
    def for_period(
        events: tuple[RequestEvent, ...],
        period: str,
        now: datetime | None = None,
    ) -> tuple[RequestEvent, ...]:
        now = now or datetime.now(timezone.utc)
        start = now - PERIODS[period]
        return tuple(event for event in events if start <= event.timestamp <= now)

    @staticmethod
    def valid_timeseries_combination(period: str, bucket: str) -> bool:
        points = PERIODS[period].total_seconds() / BUCKET_SECONDS[bucket]
        return points <= 1_500 and not (period == '24h' and bucket != 'hour')

    @staticmethod
    def _count_between(
        events: tuple[RequestEvent, ...],
        start: datetime,
        end: datetime,
    ) -> int:
        return sum(start <= event.timestamp <= end for event in events)

    @staticmethod
    def _time_boundaries(now: datetime | None) -> tuple[datetime, datetime]:
        instant = now or datetime.now(timezone.utc)
        if instant.tzinfo is None:
            raise ValueError('Timestamp de referência deve incluir timezone.')
        local_now = instant.astimezone(REPORT_TIME_ZONE)
        now_utc = local_now.astimezone(timezone.utc)
        today_start = local_now.replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0,
        ).astimezone(timezone.utc)
        return now_utc, today_start

    @staticmethod
    def _recent_item(event: RequestEvent) -> dict:
        return {
            'timestamp': event.timestamp,
            'application_id': event.application_id,
            'application': event.application_name,
            'ip': event.remote_addr,
            'method': event.method,
            'path': event.uri,
            'normalized_path': event.normalized_path,
            'status': event.status,
            'latency_ms': (RequestStatistics._rounded(event.request_time * 1_000)
                           if event.request_time is not None else None),
            'upstream_latency_ms': (
                RequestStatistics._rounded(event.upstream_response_time * 1_000)
                if event.upstream_response_time is not None
                else None
            ),
            'bytes_sent': event.body_bytes_sent,
            'user_agent': event.user_agent,
        }

    @staticmethod
    def _rate(count: int, total: int) -> float:
        return RequestStatistics._rounded((count / total * 100) if total else 0)

    @staticmethod
    def _rounded(value: float) -> float:
        return round(value, 2)
