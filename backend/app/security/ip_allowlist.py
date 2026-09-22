from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import IPNetwork
from app.security.client_ip import ClientIPResolver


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
        if scope['type'] == 'http' and (
            scope['path'] == '/api' or scope['path'].startswith('/api/')
        ):
            address = self.client_ip_resolver.resolve(Request(scope))
            if address is None or not any(
                address in network for network in self.allowed_client_ips
            ):
                response = JSONResponse(
                    status_code=403,
                    content={'detail': 'Acesso não autorizado.'},
                )
                await response(scope, receive, send)
                return

        await self.app(scope, receive, send)
