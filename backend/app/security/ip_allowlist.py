import logging

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import IPNetwork
from app.security.client_ip import ClientIPResolver

logger = logging.getLogger(__name__)


class IPAllowlistMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        allowed_client_ips: tuple[IPNetwork, ...],
        client_ip_resolver: ClientIPResolver,
    ) -> None:
        self.app = app
        self.allowed_client_ips = allowed_client_ips
        self.client_ip_resolver = client_ip_resolver

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # The backend port belongs exclusively to Sentinel. Protecting every
        # HTTP request avoids route and root_path changes creating public gaps.
        if scope['type'] == 'http':
            address = self.client_ip_resolver.resolve(Request(scope))
            if address is None or not any(
                address in network for network in self.allowed_client_ips
            ):
                logger.warning(
                    'Blocked request from client IP: ip=%s method=%r path=%r',
                    address if address is not None else 'unresolved',
                    scope.get('method', 'UNKNOWN'),
                    scope.get('path', ''),
                )
                response = JSONResponse(
                    status_code=403,
                    content={'detail': 'Acesso não autorizado.'},
                )
                await response(scope, receive, send)
                return

        await self.app(scope, receive, send)
