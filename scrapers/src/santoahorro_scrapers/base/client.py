import ipaddress
import socket
import time
from urllib.parse import urlparse

import httpx

DEFAULT_USER_AGENT = "santoahorro-bot/0.1 (+https://santoahorro.ar)"


def _is_disallowed_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_outbound_url(url: str, *, resolve_dns: bool = False) -> str:
    """Reject non-HTTP(S) schemes and private/loopback/link-local hosts (SSRF guard)."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme!r}")
    if not parsed.hostname:
        raise ValueError("URL must include a hostname")

    hostname = parsed.hostname.lower().strip(".")
    if hostname == "localhost" or hostname.endswith(".local"):
        raise ValueError(f"Disallowed local hostname: {hostname!r}")

    try:
        ip_obj = ipaddress.ip_address(hostname)
    except ValueError:
        ip_obj = None

    if ip_obj is not None and _is_disallowed_ip(ip_obj):
        raise ValueError(f"Disallowed IP target: {hostname!r}")

    if resolve_dns and ip_obj is None:
        for _, _, _, _, sockaddr in socket.getaddrinfo(hostname, None):
            resolved = ipaddress.ip_address(sockaddr[0])
            if _is_disallowed_ip(resolved):
                raise ValueError(f"Hostname {hostname!r} resolved to disallowed IP {resolved}")

    return url


def fetch_text(
    url: str,
    *,
    timeout: float = 15.0,
    max_retries: int = 2,
    user_agent: str = DEFAULT_USER_AGENT,
) -> str:
    """Polite HTTP GET helper with SSRF checks, explicit timeout, and retry backoff."""
    validate_outbound_url(url, resolve_dns=True)
    headers = {"User-Agent": user_agent}

    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            with httpx.Client(timeout=timeout, follow_redirects=False, headers=headers) as client:
                response = client.get(url)
                response.raise_for_status()
                return response.text
        except httpx.HTTPError as exc:
            last_exc = exc
            if attempt < max_retries:
                time.sleep(0.5 * (2**attempt))

    raise RuntimeError(f"Failed to fetch {url} after {max_retries + 1} attempts") from last_exc
