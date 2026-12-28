from collections.abc import Callable

from django.conf import settings
from django.http import HttpRequest, HttpResponse

STRICT_API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
DOCS_CSP = (
    "default-src 'self' https://cdn.jsdelivr.net; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https://cdn.jsdelivr.net; "
    "frame-ancestors 'none'"
)


class SecurityHeadersMiddleware:
    """Emit baseline security headers directly from Django (defense-in-depth beyond edge proxy)."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        if settings.ENABLE_API_DOCS and request.path.startswith("/api/docs"):
            csp = DOCS_CSP
        elif request.path.startswith(f"/{settings.ADMIN_URL}"):
            csp = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "img-src 'self' data: https://tile.openstreetmap.org "
                "https://*.tile.openstreetmap.org; "
                "connect-src 'self' https://tile.openstreetmap.org "
                "https://*.tile.openstreetmap.org; "
                "frame-ancestors 'none'; base-uri 'self'"
            )
        else:
            csp = STRICT_API_CSP

        response.setdefault("Content-Security-Policy", csp)
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("X-Frame-Options", "DENY")
        response.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), payment=(), usb=(), interest-cohort=()",
        )
        return response
