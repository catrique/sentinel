from ipaddress import IPv4Address, IPv6Address, ip_address

from starlette.requests import Request

from app.core.config import IPNetwork

IPAddress = IPv4Address | IPv6Address


class ClientIPResolver:
    def __init__(self, trusted_proxy_ips: tuple[IPNetwork, ...]) -> None:
        self.trusted_proxy_ips = trusted_proxy_ips

    def resolve(self, request: Request) -> IPAddress | None:
        if request.client is None:
            return None

        peer = self._parse_address(request.client.host)
        if peer is None or not self._is_trusted(peer):
            return peer

        forwarded = request.headers.getlist('x-forwarded-for')
        if forwarded:
            # Proxies append their peer to the right. Never trust the first
            # entry blindly: it may have been supplied by the client itself.
            chain = ','.join(forwarded).split(',')
            addresses = [self._parse_address(entry.strip()) for entry in chain]
            # Validate the complete header before using any entry. Otherwise a
            # malformed value to the left of a valid address could be ignored.
            if any(address is None for address in addresses):
                return None
            for address in reversed(addresses):
                assert address is not None
                if not self._is_trusted(address):
                    return address
            return addresses[0]

        real_ip = request.headers.getlist('x-real-ip')
        if real_ip:
            return self._parse_address(real_ip[0].strip()) if len(real_ip) == 1 else None

        return peer

    def _is_trusted(self, address: IPAddress) -> bool:
        return any(address in network for network in self.trusted_proxy_ips)

    @staticmethod
    def _parse_address(value: str) -> IPAddress | None:
        # Zone identifiers and host:port strings are not client IP addresses.
        if '%' in value:
            return None
        try:
            return ip_address(value)
        except ValueError:
            return None
