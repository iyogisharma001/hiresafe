"""Decide which IP address a request really came from.

Headers can be written by anyone, so they are ignored unless the connection itself comes from the
hosting provider's proxy. Any doubt falls back to the connecting address: several students may then
share a limit, but nobody can get around it.
"""

import hashlib
import hmac
import logging
from collections.abc import Sequence
from functools import lru_cache
from ipaddress import IPv4Address, IPv6Address, IPv6Network, ip_address

from starlette.requests import Request

from app.core.config import Settings

logger = logging.getLogger(__name__)


def _parse(value: str) -> IPv4Address | IPv6Address | None:
    try:
        address = ip_address(value.strip())
    except ValueError:
        return None
    if isinstance(address, IPv6Address) and address.ipv4_mapped:
        return address.ipv4_mapped
    return address


def client_ip(peer: str, header_values: Sequence[str], settings: Settings) -> tuple[str, bool]:
    """The client's address, and whether it came from the trusted proxy's header."""
    connected = _parse(peer)
    if connected is None:
        return "unknown", False
    from_proxy = any(connected in network for network in settings.trusted_proxy_networks)
    if settings.client_ip_header and from_proxy and len(header_values) == 1:
        claimed = _parse(header_values[0])
        if claimed is not None:
            return str(claimed), True
    return str(connected), False


def request_client_ip(request: Request, settings: Settings) -> tuple[str, bool]:
    peer = request.client.host if request.client else ""
    name = settings.client_ip_header
    values = request.headers.getlist(name) if name else []
    address, from_proxy = client_ip(peer, values, settings)
    connected = _parse(peer)
    # Hosting proxies connect from private addresses. A public one could be a visitor: never log it.
    if values and not from_proxy and connected is not None and not connected.is_global:
        hint_untrusted_proxy(str(connected))
    return address, from_proxy


@lru_cache(maxsize=1)
def hint_untrusted_proxy(address: str) -> None:
    """Tell the owner which network to trust. The cache keeps this to about one line per proxy."""
    logger.warning(
        "Ignored the client IP header: it came from %s, which TRUSTED_PROXY_CIDRS doesn't list. "
        "If this is the hosting proxy, add its network (docs/DEPLOY.md).",
        address,
    )


def rate_limit_subject(address: str, settings: Settings) -> str:
    """A keyed hash that stands for the address. The address itself is never stored."""
    parsed = _parse(address)
    if isinstance(parsed, IPv6Address):
        # One home or phone usually controls a whole /64, so it counts as one.
        address = str(IPv6Network((parsed, 64), strict=False))
    key = settings.rate_limit_secret.get_secret_value().encode()
    return hmac.new(key, address.encode(), hashlib.sha256).hexdigest()
