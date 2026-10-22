from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class RequestEvent:
    timestamp: datetime
    remote_addr: str | None
    forwarded_for: str | None
    host: str
    method: str
    uri: str
    request_uri: str | None
    status: int
    request_length: int
    body_bytes_sent: int
    request_time: float | None
    upstream_connect_time: float | None
    upstream_header_time: float | None
    upstream_response_time: float | None
    upstream_status: str | None
    referer: str | None
    user_agent: str | None
    application_id: str | None = None
    application_name: str = 'Não identificado'
    normalized_path: str = ''
    use_for_popularity: bool = True
