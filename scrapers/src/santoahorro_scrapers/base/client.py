import ipaddress
import socket
import time
from typing import Any
from urllib.parse import urlparse

import httpx

DEFAULT_USER_AGENT = "santoahorro-bot/0.1 (+https://santoahorro.ar)"
BROWSER_LIKE_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_RETRYABLE_STATUS_CODES = frozenset({429, 502, 503, 504})
_BLOCK_MARKERS = (
    "web page blocked!",
    "attack id:",
    "gz-account-verification-index",
    "suspicious-traffic-frontend",
)


class SourceBlockedError(RuntimeError):
    """Raised when an upstream source serves a WAF/login block page (never bypassed)."""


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


def check_not_blocked(url: str, status_code: int, body: str) -> None:
    """Detect WAF / login wall responses and fail loudly without attempting bypass."""
    lower = body[:4096].lower()
    if status_code == 403 or any(marker in lower for marker in _BLOCK_MARKERS):
        raise SourceBlockedError(f"Upstream blocked request to {url} (HTTP {status_code})")


class HttpClient:
    """Polite synchronous HTTP client with SSRF validation and retry backoff."""

    def __init__(
        self,
        *,
        timeout: float = 20.0,
        max_retries: int = 2,
        user_agent: str = DEFAULT_USER_AGENT,
        resolve_dns: bool = True,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.timeout = timeout
        self.max_retries = max_retries
        self.user_agent = user_agent
        self.resolve_dns = resolve_dns
        self._client = httpx.Client(
            timeout=timeout,
            follow_redirects=False,
            headers={"User-Agent": user_agent},
            transport=transport,
        )

    def __enter__(self) -> "HttpClient":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        content: str | bytes | None = None,
        json_body: Any = None,
        timeout: float | None = None,
    ) -> httpx.Response:
        validate_outbound_url(url, resolve_dns=self.resolve_dns)
        req_headers = {"User-Agent": self.user_agent}
        if headers:
            req_headers.update(headers)

        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self._client.request(
                    method,
                    url,
                    headers=req_headers,
                    params=params,
                    content=content,
                    json=json_body,
                    timeout=timeout or self.timeout,
                )
                if response.status_code in _RETRYABLE_STATUS_CODES and attempt < self.max_retries:
                    time.sleep(0.5 * (2**attempt))
                    continue
                check_not_blocked(url, response.status_code, response.text)
                response.raise_for_status()
                return response
            except SourceBlockedError:
                raise
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    time.sleep(0.5 * (2**attempt))
                    continue
                raise RuntimeError(
                    f"Failed {method} {url} after {self.max_retries + 1} attempts"
                ) from last_exc

        raise RuntimeError(f"Failed {method} {url} after {self.max_retries + 1} attempts")

    def get_text(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> str:
        return self._request("GET", url, headers=headers, params=params, timeout=timeout).text

    def get_json(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> Any:
        merged = {"Accept": "application/json"}
        if headers:
            merged.update(headers)
        return self._request("GET", url, headers=merged, params=params, timeout=timeout).json()

    def post_text(
        self,
        url: str,
        *,
        content: str | bytes,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> str:
        return self._request("POST", url, content=content, headers=headers, timeout=timeout).text

    def post_json(
        self,
        url: str,
        *,
        content: str | bytes | None = None,
        json_body: Any = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> Any:
        merged = {"Accept": "application/json"}
        if headers:
            merged.update(headers)
        return self._request(
            "POST",
            url,
            content=content,
            json_body=json_body,
            headers=merged,
            timeout=timeout,
        ).json()


def fetch_text(
    url: str,
    *,
    timeout: float = 15.0,
    max_retries: int = 2,
    user_agent: str = DEFAULT_USER_AGENT,
) -> str:
    """Polite HTTP GET helper with SSRF checks, explicit timeout, and retry backoff."""
    with HttpClient(timeout=timeout, max_retries=max_retries, user_agent=user_agent) as client:
        return client.get_text(url)
