import json
import re
from datetime import datetime, timezone
from ipaddress import ip_address
from math import isfinite
from threading import Lock
from typing import Any

from app.modules.requests.entities.request_event import RequestEvent


class NginxJsonLogParser:
    _combined = re.compile(
        r'^(?P<remote>\S+) \S+ \S+ \[(?P<time>[^]]+)\] '
        r'"(?P<request>[^"]*)" (?P<status>\d{3}) (?P<bytes>\d+|-)'
        r'(?: "[^"]*" "(?P<user_agent>[^"]*)")?\s*$'
    )
    def __init__(self) -> None:
        self._counter_lock = Lock()
        self.parsed_lines = 0
        self.invalid_lines = 0

    def parse(self, line: str | bytes) -> RequestEvent | None:
        try:
            if isinstance(line, bytes):
                line = line.decode('utf-8')
            if line.lstrip().startswith('{'):
                payload = json.loads(line)
            else:
                payload = self._parse_combined(line)
            if not isinstance(payload, dict):
                raise ValueError('A linha JSON deve ser um objeto.')
            event = self._to_event(payload)
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            with self._counter_lock:
                self.invalid_lines += 1
            return None

        with self._counter_lock:
            self.parsed_lines += 1
        return event

    def _to_event(self, payload: dict[str, Any]) -> RequestEvent:
        status = self._required_int(payload, 'status')
        if not 100 <= status <= 599:
            raise ValueError('Status HTTP inválido.')

        return RequestEvent(
            timestamp=self._timestamp(payload.get('timestamp', payload.get('time'))),
            # remote_addr is already resolved by Nginx. Sentinel validates and
            # presents it, but never reconstructs a proxy chain.
            remote_addr=self._client_ip(payload.get('remote_addr')),
            # Forwarded headers are never trusted as client identity.
            forwarded_for=None,
            host=self._optional_string(payload.get('host')) or '',
            method=self._required_string(payload, 'method' if 'method' in payload else 'request_method').upper(),
            uri=self._required_string(payload, 'uri'),
            request_uri=None,
            status=status,
            request_length=0,
            body_bytes_sent=self._non_negative_int(payload, 'body_bytes_sent') if 'body_bytes_sent' in payload else 0,
            request_time=self._non_negative_float(payload, 'request_time') if payload.get('request_time') not in (None, '-') else None,
            upstream_connect_time=None,
            upstream_header_time=None,
            upstream_response_time=self._optional_upstream_time(
                payload.get('upstream_response_time')
            ),
            upstream_status=self._optional_string(payload.get('upstream_status')),
            referer=None,
            user_agent=self._optional_string(payload.get('user_agent')),
        )

    @staticmethod
    def _timestamp(value: Any) -> datetime:
        if not isinstance(value, str):
            raise TypeError('Timestamp deve ser texto.')
        try:
            timestamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
        except ValueError:
            timestamp = datetime.strptime(value, '%d/%b/%Y:%H:%M:%S %z')
        if timestamp.tzinfo is None:
            raise ValueError('Timestamp deve possuir timezone.')
        return timestamp.astimezone(timezone.utc)

    @classmethod
    def _parse_combined(cls, line: str) -> dict[str, Any]:
        match = cls._combined.fullmatch(line.strip())
        if match is None:
            raise ValueError('Formato de access log desconhecido.')
        request = match.group('request').split(' ', 2)
        if len(request) != 3 or not request[1].startswith('/'):
            raise ValueError('Linha sem método ou caminho HTTP.')
        return {
            'timestamp': match.group('time'), 'remote_addr': match.group('remote'),
            'method': request[0], 'uri': request[1].split('?', 1)[0],
            'status': match.group('status'), 'body_bytes_sent': 0 if match.group('bytes') == '-' else match.group('bytes'),
            'user_agent': match.group('user_agent'),
        }

    @classmethod
    def _client_ip(cls, value: Any) -> str | None:
        try:
            text = cls._optional_string(value)
            return str(ip_address(text.strip())) if text is not None else None
        except (TypeError, ValueError):
            return None

    @classmethod
    def _required_string(cls, payload: dict[str, Any], key: str) -> str:
        value = cls._optional_string(payload[key])
        if value is None:
            raise ValueError(f'{key} não pode ser vazio.')
        return value

    @staticmethod
    def _optional_string(value: Any) -> str | None:
        if value is None or value == '' or value == '-':
            return None
        if isinstance(value, str):
            return value
        raise TypeError('Valor textual inválido.')

    @staticmethod
    def _required_int(payload: dict[str, Any], key: str) -> int:
        value = payload[key]
        if isinstance(value, bool):
            raise TypeError('Booleano não é número válido.')
        number = int(value)
        if isinstance(value, float) and value != number:
            raise ValueError('Número inteiro inválido.')
        return number

    @classmethod
    def _non_negative_int(cls, payload: dict[str, Any], key: str) -> int:
        value = cls._required_int(payload, key)
        if value < 0:
            raise ValueError(f'{key} não pode ser negativo.')
        return value

    @staticmethod
    def _non_negative_float(payload: dict[str, Any], key: str) -> float:
        value = payload[key]
        if isinstance(value, bool):
            raise TypeError('Booleano não é número válido.')
        number = float(value)
        if not isfinite(number) or number < 0:
            raise ValueError(f'{key} não pode ser negativo.')
        return number

    @classmethod
    def _optional_upstream_time(cls, value: Any) -> float | None:
        text = cls._optional_string(value)
        if text is None:
            return None
        candidates = text.replace(':', ',').split(',')
        for candidate in reversed(candidates):
            candidate = candidate.strip()
            if candidate and candidate != '-':
                number = float(candidate)
                if not isfinite(number) or number < 0:
                    raise ValueError('Tempo de upstream não pode ser negativo.')
                return number
        return None
