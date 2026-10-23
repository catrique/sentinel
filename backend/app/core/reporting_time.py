"""Reporting calendar boundaries; persisted event instants remain UTC."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

REPORT_TIME_ZONE = ZoneInfo('America/Sao_Paulo')


def local_day(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError('Reporting timestamp must include a timezone')
    return value.astimezone(REPORT_TIME_ZONE).date().isoformat()


def today() -> str:
    return local_day(datetime.now(timezone.utc))
