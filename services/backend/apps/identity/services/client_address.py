"""Resolve account-limit addresses through explicitly trusted proxies."""

from ipaddress import IPv6Address, ip_address

from django.conf import settings
from django.core.exceptions import PermissionDenied


MAX_FORWARDED_HOPS = 32
MAX_FORWARDED_BYTES = 2048


def _address(value):
    try:
        address = ip_address(value)
    except ValueError:
        raise PermissionDenied('Client address unavailable.') from None
    if isinstance(address, IPv6Address) and address.ipv4_mapped:
        return address.ipv4_mapped
    return address


def client_address(request):
    """Return the nearest untrusted address; ignore direct-client headers."""
    peer = _address(request.META.get('REMOTE_ADDR', ''))
    trusted = settings.TRUSTED_PROXY_IPS
    if peer not in trusted:
        return str(peer)

    forwarded = request.headers.get('X-Forwarded-For', '')
    if not forwarded or len(forwarded) > MAX_FORWARDED_BYTES:
        raise PermissionDenied('Client address unavailable.')
    hops = forwarded.split(',')
    if len(hops) > MAX_FORWARDED_HOPS:
        raise PermissionDenied('Client address unavailable.')
    for hop in reversed(hops):
        address = _address(hop.strip())
        if address not in trusted:
            return str(address)
    raise PermissionDenied('Client address unavailable.')
