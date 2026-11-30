import ipaddress
import socket
from urllib.parse import urlparse


def _is_unsafe_ip(ip) -> bool:
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        return _is_unsafe_ip(mapped)
    sixtofour = getattr(ip, "sixtofour", None)
    if sixtofour is not None and _is_unsafe_ip(sixtofour):
        return True
    teredo = getattr(ip, "teredo", None)
    if teredo is not None and (_is_unsafe_ip(teredo[0]) or _is_unsafe_ip(teredo[1])):
        return True
    return (
        not ip.is_global
        or ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def _is_metadata_or_link_local(ip) -> bool:
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        return _is_metadata_or_link_local(mapped)
    return ip.is_link_local or ip.is_multicast or ip.is_unspecified


def is_safe_external_url(url: str, allow_private: bool = False) -> bool:
    """
    Vérifie qu'une URL est sécurisée et ne cible pas le réseau local ou les IP privées (SSRF).
    """
    if not isinstance(url, str) or not url.strip():
        return False

    try:
        parsed = urlparse(url.strip())
        allowed_schemes = ("http", "https") if allow_private else ("https",)
        if parsed.scheme not in allowed_schemes or not parsed.netloc:
            return False
        if parsed.username or parsed.password:
            return False

        hostname = parsed.hostname
        if not hostname:
            return False

        check_fn = _is_metadata_or_link_local if allow_private else _is_unsafe_ip

        # Validate direct IP address
        try:
            return not check_fn(ipaddress.ip_address(hostname))
        except ValueError:
            pass

        if allow_private:
            return True

        # DNS resolution check to prevent private / loopback IP SSRF
        for item in socket.getaddrinfo(hostname, None):
            resolved_ip = ipaddress.ip_address(item[4][0])
            if _is_unsafe_ip(resolved_ip):
                return False

        return True
    except Exception:
        return False
