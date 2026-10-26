import ipaddress
import socket
from urllib.parse import urlparse, urlunparse

import httpx

from app.core.errors import AppError

PROHIBITED_NETWORKS = [
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),  # Link-local & cloud metadata (169.254.169.254)
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("192.88.99.0/24"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("198.18.0.0/15"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
    ipaddress.ip_network("224.0.0.0/4"),
    ipaddress.ip_network("240.0.0.0/4"),
    ipaddress.ip_network("255.255.255.255/32"),
    # IPv6
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
    ipaddress.ip_network("ff00::/8"),
]


def is_prohibited_ip(ip_str: str) -> bool:
    """Checks whether an IP address belongs to loopback, private, link-local, or cloud metadata ranges."""
    try:
        ip = ipaddress.ip_address(ip_str)
        if ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_multicast or ip.is_reserved:
            return True
        return any(ip in net for net in PROHIBITED_NETWORKS)
    except ValueError:
        return True


def validate_safe_url(raw_url: str) -> str:
    """
    Validates a URL against SSRF vulnerabilities:
    - Enforces http or https scheme
    - Disallows userinfo credentials in host
    - Resolves DNS and blocks loopback, private, link-local, and cloud metadata IPs
    """
    if not raw_url or not isinstance(raw_url, str):
        raise AppError("URL cannot be empty", code="INVALID_URL", status_code=400)

    parsed = urlparse(raw_url.strip())
    if parsed.scheme.lower() not in ("http", "https"):
        raise AppError(f"Prohibited scheme: '{parsed.scheme}'. Only http and https are allowed.", code="INVALID_URL_SCHEME", status_code=400)

    host = parsed.hostname
    if not host:
        raise AppError("URL missing valid host", code="INVALID_URL", status_code=400)

    # Disallow userinfo
    if parsed.username or parsed.password:
        raise AppError("URLs with embedded credentials are not allowed", code="INVALID_URL", status_code=400)

    # Disallow known local identifiers directly
    if host.lower() in ("localhost", "127.0.0.1", "0.0.0.0", "::1", "metadata.google.internal"):
        raise AppError(f"Access to local host '{host}' is prohibited", code="SSRF_BLOCKED", status_code=400)

    # Resolve hostname via DNS
    try:
        addr_info = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise AppError(f"Failed to resolve host '{host}': {exc}", code="DNS_RESOLUTION_FAILED", status_code=400)

    for item in addr_info:
        sockaddr = item[4]
        ip = str(sockaddr[0])
        if is_prohibited_ip(ip):
            raise AppError(f"Host '{host}' resolves to prohibited IP address: {ip}", code="SSRF_BLOCKED", status_code=400)

    # Re-normalize URL
    clean_url = urlunparse((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        parsed.path,
        parsed.params,
        parsed.query,
        "",  # Strip fragment
    ))
    return clean_url


def safe_fetch_url(
    url: str,
    timeout: float = 10.0,
    max_bytes: int = 10_000_000,
) -> tuple[int, dict[str, str], bytes]:
    """
    Fetches URL content safely, validating every redirect hop against SSRF.
    Enforces maximum response size and timeout.
    """
    current_url = validate_safe_url(url)
    max_redirects = 5

    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        for _ in range(max_redirects):
            response = client.get(current_url)
            # Check redirect hops
            if response.status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("Location")
                if not location:
                    break
                # Handle relative redirect
                next_url = httpx.URL(current_url).join(location)
                current_url = validate_safe_url(str(next_url))
                continue

            # Read content with byte cap
            content = response.content
            if len(content) > max_bytes:
                raise AppError(f"Response exceeds maximum allowed size ({max_bytes} bytes)", code="PAYLOAD_TOO_LARGE", status_code=413)

            return response.status_code, dict(response.headers), content

        raise AppError("Exceeded maximum redirect hops", code="TOO_MANY_REDIRECTS", status_code=400)
