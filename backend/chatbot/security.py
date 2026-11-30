import ipaddress
import socket
from urllib.parse import urlparse


def _is_unsafe_ip(ip) -> bool:
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
    )


def is_safe_external_url(url: str, allow_private: bool = False) -> bool:
    """
    Vérifie qu'une URL est sécurisée et ne cible pas le réseau local ou les IP privées (SSRF).
    """
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return False

        hostname = parsed.hostname
        if not hostname:
            return False

        if allow_private:
            return True

        # Validate direct IP address
        try:
            return not _is_unsafe_ip(ipaddress.ip_address(hostname))
        except ValueError:
            pass

        # DNS resolution check to prevent private / loopback IP SSRF
        for item in socket.getaddrinfo(hostname, None):
            resolved_ip = ipaddress.ip_address(item[4][0])
            if _is_unsafe_ip(resolved_ip):
                return False

        return True
    except Exception:
        return False
