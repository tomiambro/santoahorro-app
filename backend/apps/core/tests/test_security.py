import uuid

import pytest
from django.conf import settings
from django.test import Client, RequestFactory

from apps.core.network import get_client_ip
from apps.core.ratelimit import check_rate_limit


def test_security_settings_baseline() -> None:
    assert settings.SESSION_COOKIE_HTTPONLY is True
    assert settings.SESSION_COOKIE_SAMESITE == "Lax"
    assert settings.CSRF_COOKIE_SAMESITE == "Lax"
    assert settings.CORS_ALLOW_ALL_ORIGINS is False
    assert settings.CORS_ALLOW_CREDENTIALS is True
    assert settings.X_FRAME_OPTIONS == "DENY"


def test_security_headers_emitted_by_django() -> None:
    client = Client()
    response = client.get("/api/meta")
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["X-Frame-Options"] == "DENY"
    assert response["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "default-src 'none'" in response["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in response["Content-Security-Policy"]


def test_get_client_ip_trusts_proxy_headers_only_from_trusted_proxy() -> None:
    factory = RequestFactory()

    trusted_req = factory.get(
        "/api/meta",
        REMOTE_ADDR="172.18.0.5",
        HTTP_CF_CONNECTING_IP="203.0.113.42",
    )
    assert get_client_ip(trusted_req) == "203.0.113.42"

    spoofed_req = factory.get(
        "/api/meta",
        REMOTE_ADDR="198.51.100.77",
        HTTP_CF_CONNECTING_IP="203.0.113.42",
        HTTP_X_FORWARDED_FOR="1.2.3.4",
    )
    assert get_client_ip(spoofed_req) == "198.51.100.77"

    xff_req = factory.get(
        "/api/meta",
        REMOTE_ADDR="127.0.0.1",
        HTTP_X_FORWARDED_FOR="198.51.100.9, 172.18.0.2",
    )
    assert get_client_ip(xff_req) == "198.51.100.9"


@pytest.mark.django_db
def test_rate_limit_enforces_limit_using_cache() -> None:
    identifier = f"user-{uuid.uuid4().hex}"
    first = check_rate_limit("test_scope", identifier, limit=2, window_seconds=30)
    second = check_rate_limit("test_scope", identifier, limit=2, window_seconds=30)
    third = check_rate_limit("test_scope", identifier, limit=2, window_seconds=30)

    assert first.allowed is True
    assert first.remaining == 1
    assert second.allowed is True
    assert second.remaining == 0
    assert third.allowed is False
    assert third.retry_after == 30
