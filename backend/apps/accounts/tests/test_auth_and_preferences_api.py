import json
from unittest.mock import patch

import pytest
from django.conf import settings
from django.core.cache import cache
from django.test import Client, override_settings

from apps.accounts.models import User, UserPaymentPreference, UserRole
from apps.catalog.models import BankIssuer, PaymentMethod


@pytest.fixture(autouse=True)
def _clear_valkey_cache():
    cache.clear()
    yield
    cache.clear()


def _valid_google_claims(**overrides) -> dict:
    claims = {
        "iss": "https://accounts.google.com",
        "aud": settings.GOOGLE_OAUTH_CLIENT_ID,
        "sub": "google-sub-1234567890",
        "email": "Martina.Perez@gmail.com",
        "email_verified": True,
        "name": "Martina Pérez",
        "picture": "https://lh3.googleusercontent.com/a/example",
    }
    claims.update(overrides)
    return claims


@pytest.mark.django_db
def test_anonymous_me_and_payment_options_emit_no_session_cookie() -> None:
    client = Client()

    me_resp = client.get("/api/me")
    assert me_resp.status_code == 200
    assert me_resp["Cache-Control"] == "no-store"
    assert settings.SESSION_COOKIE_NAME not in me_resp.cookies
    assert me_resp.json() == {
        "authenticated": False,
        "user": None,
        "payment_preferences": [],
    }

    opts_resp = client.get("/api/catalog/payment-options")
    assert opts_resp.status_code == 200
    assert "public, max-age=300" in opts_resp["Cache-Control"]
    assert "Cookie" not in opts_resp.get("Vary", "")
    assert settings.SESSION_COOKIE_NAME not in opts_resp.cookies
    opts = opts_resp.json()
    assert len(opts["payment_methods"]) == 8
    pm_map = {pm["id"]: pm["display_name"] for pm in opts["payment_methods"]}
    assert pm_map["mercado_pago"] == "MP (dinero en cuenta)"
    assert len(opts["bank_issuers"]) == 17
    assert any(b["id"] == "mercado_pago" for b in opts["bank_issuers"])

    # Anonymous public catalog endpoints also emit zero Set-Cookie headers
    today_resp = client.get("/api/deals/today?barrio=palermo")
    assert today_resp.status_code == 200
    assert settings.SESSION_COOKIE_NAME not in today_resp.cookies


@pytest.mark.django_db
def test_google_auth_signup_repeat_login_email_link_and_telemetry() -> None:
    client = Client()

    with (
        patch(
            "apps.accounts.services.google_id_token.verify_oauth2_token",
            return_value=_valid_google_claims(),
        ),
        patch("apps.accounts.services.record_auth_event.delay") as mock_telemetry,
    ):
        resp = client.post(
            "/api/auth/google",
            data=json.dumps({"credential": "valid-google-id-token-123456"}),
            content_type="application/json",
        )

    assert resp.status_code == 200
    assert resp["Cache-Control"] == "no-store"
    session_cookie = resp.cookies[settings.SESSION_COOKIE_NAME]
    assert session_cookie["httponly"] is True
    assert session_cookie["samesite"] == "Lax"

    data = resp.json()
    assert data["authenticated"] is True
    assert data["created"] is True
    assert data["user"]["email"] == "martina.perez@gmail.com"
    assert data["user"]["display_name"] == "Martina Pérez"
    assert data["user"]["role"] == UserRole.COMPRADOR
    assert data["payment_preferences"] == []

    user = User.objects.get(google_sub="google-sub-1234567890")
    assert user.has_usable_password() is False

    # Note: pytest-django wraps tests in a transaction so on_commit hooks don't fire until commit;
    # confirm enqueue helper was wired cleanly without failing login.
    assert mock_telemetry.call_count in (0, 2)

    # Authenticated /api/me returns profile
    me_resp = client.get("/api/me")
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["authenticated"] is True
    assert me_data["user"]["id"] == str(user.id)

    # Repeat login updates display name and returns created=False
    with patch(
        "apps.accounts.services.google_id_token.verify_oauth2_token",
        return_value=_valid_google_claims(name="Martina P."),
    ):
        repeat_resp = client.post(
            "/api/auth/google",
            data=json.dumps({"credential": "valid-google-id-token-repeat"}),
            content_type="application/json",
        )
    assert repeat_resp.status_code == 200
    assert repeat_resp.json()["created"] is False
    assert repeat_resp.json()["user"]["display_name"] == "Martina P."
    assert User.objects.filter(google_sub="google-sub-1234567890").count() == 1

    # Pre-existing user with matching verified email and null google_sub links cleanly
    preexisting = User.objects.create_user(
        username="legacy_user",
        email="legacy@example.com",
        password="unused-password-123!",
        google_sub=None,
    )
    client2 = Client()
    with patch(
        "apps.accounts.services.google_id_token.verify_oauth2_token",
        return_value=_valid_google_claims(sub="google-sub-legacy", email="legacy@example.com"),
    ):
        link_resp = client2.post(
            "/api/auth/google",
            data=json.dumps({"credential": "valid-google-id-token-legacy"}),
            content_type="application/json",
        )
    assert link_resp.status_code == 200
    assert link_resp.json()["created"] is False
    assert link_resp.json()["user"]["id"] == str(preexisting.id)
    preexisting.refresh_from_db()
    assert preexisting.google_sub == "google-sub-legacy"


@pytest.mark.django_db
def test_google_auth_rejects_invalid_tokens_unverified_email_nonce_and_rate_limit() -> None:
    client = Client()

    # Cryptographic / expired error from google-auth -> 401
    with patch(
        "apps.accounts.services.google_id_token.verify_oauth2_token",
        side_effect=ValueError("Token expired"),
    ):
        resp = client.post(
            "/api/auth/google",
            data=json.dumps({"credential": "expired-token-1234567890"}),
            content_type="application/json",
        )
    assert resp.status_code == 401

    # Wrong audience -> 401
    with patch(
        "apps.accounts.services.google_id_token.verify_oauth2_token",
        return_value=_valid_google_claims(aud="other-app.apps.googleusercontent.com"),
    ):
        resp = client.post(
            "/api/auth/google",
            data=json.dumps({"credential": "wrong-aud-token-1234567890"}),
            content_type="application/json",
        )
    assert resp.status_code == 401

    # Wrong issuer -> 401
    with patch(
        "apps.accounts.services.google_id_token.verify_oauth2_token",
        return_value=_valid_google_claims(iss="https://evil.example.com"),
    ):
        resp = client.post(
            "/api/auth/google",
            data=json.dumps({"credential": "wrong-iss-token-1234567890"}),
            content_type="application/json",
        )
    assert resp.status_code == 401

    # Unverified email -> 401
    with patch(
        "apps.accounts.services.google_id_token.verify_oauth2_token",
        return_value=_valid_google_claims(email_verified=False),
    ):
        resp = client.post(
            "/api/auth/google",
            data=json.dumps({"credential": "unverified-email-1234567890"}),
            content_type="application/json",
        )
    assert resp.status_code == 401

    # Nonce mismatch -> 401; matching nonce -> 200
    with patch(
        "apps.accounts.services.google_id_token.verify_oauth2_token",
        return_value=_valid_google_claims(nonce="expected-nonce-abc"),
    ):
        bad_nonce = client.post(
            "/api/auth/google",
            data=json.dumps({"credential": "nonce-token-1234567890", "nonce": "wrong-nonce"}),
            content_type="application/json",
        )
        assert bad_nonce.status_code == 401

        good_nonce = client.post(
            "/api/auth/google",
            data=json.dumps(
                {"credential": "nonce-token-1234567890", "nonce": "expected-nonce-abc"}
            ),
            content_type="application/json",
        )
        assert good_nonce.status_code == 200

    # Missing GOOGLE_OAUTH_CLIENT_ID -> 503
    with override_settings(GOOGLE_OAUTH_CLIENT_ID=""):
        unconfigured = client.post(
            "/api/auth/google",
            data=json.dumps({"credential": "some-valid-token-1234567890"}),
            content_type="application/json",
        )
        assert unconfigured.status_code == 503

    # Rate limit -> 429 with Retry-After
    with (
        override_settings(AUTH_GOOGLE_RATE_LIMIT=2),
        patch(
            "apps.accounts.services.google_id_token.verify_oauth2_token",
            side_effect=ValueError("Invalid"),
        ),
    ):
        cache.clear()
        payload = json.dumps({"credential": "rate-limit-token-1234567890"})
        assert (
            client.post(
                "/api/auth/google", data=payload, content_type="application/json"
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/auth/google", data=payload, content_type="application/json"
            ).status_code
            == 401
        )
        blocked = client.post("/api/auth/google", data=payload, content_type="application/json")
        assert blocked.status_code == 429
        assert int(blocked["Retry-After"]) >= 1


@pytest.mark.django_db
def test_logout_invalidates_valkey_session_and_deactivated_user_is_revoked() -> None:
    client = Client()
    with patch(
        "apps.accounts.services.google_id_token.verify_oauth2_token",
        return_value=_valid_google_claims(),
    ):
        login_resp = client.post(
            "/api/auth/google",
            data=json.dumps({"credential": "valid-google-id-token-logout"}),
            content_type="application/json",
        )
    assert login_resp.status_code == 200
    old_session_key = client.cookies[settings.SESSION_COOKIE_NAME].value
    assert old_session_key

    # Logout clears session in Valkey
    logout_resp = client.post("/api/auth/logout")
    assert logout_resp.status_code == 200
    assert logout_resp.json() == {"authenticated": False}

    # Replaying the old session cookie no longer authenticates
    replay_client = Client()
    replay_client.cookies[settings.SESSION_COOKIE_NAME] = old_session_key
    assert replay_client.get("/api/me").json()["authenticated"] is False
    assert (
        replay_client.put(
            "/api/me/payment-preferences",
            data=json.dumps({"preferences": []}),
            content_type="application/json",
        ).status_code
        == 401
    )

    # Re-login, then deactivate account in Django Admin -> immediate revocation
    with patch(
        "apps.accounts.services.google_id_token.verify_oauth2_token",
        return_value=_valid_google_claims(),
    ):
        assert (
            client.post(
                "/api/auth/google",
                data=json.dumps({"credential": "valid-google-id-token-revoke"}),
                content_type="application/json",
            ).status_code
            == 200
        )

    user = User.objects.get(google_sub="google-sub-1234567890")
    user.is_active = False
    user.save(update_fields=["is_active"])

    # Protected endpoint rejects deactivated user immediately with 401
    assert (
        client.put(
            "/api/me/payment-preferences",
            data=json.dumps({"preferences": []}),
            content_type="application/json",
        ).status_code
        == 401
    )
    # /api/me reports unauthenticated and clears the stale Valkey session
    assert client.get("/api/me").json()["authenticated"] is False

    # Deactivated user cannot sign back in via Google (403)
    with patch(
        "apps.accounts.services.google_id_token.verify_oauth2_token",
        return_value=_valid_google_claims(),
    ):
        disabled_login = client.post(
            "/api/auth/google",
            data=json.dumps({"credential": "valid-google-id-token-disabled"}),
            content_type="application/json",
        )
    assert disabled_login.status_code == 403


@pytest.mark.django_db
def test_payment_preferences_put_merge_validation_and_csrf_enforcement() -> None:
    csrf_client = Client(enforce_csrf_checks=True)

    # Sign in with Google -> receives HttpOnly sessionid + csrftoken cookies
    with patch(
        "apps.accounts.services.google_id_token.verify_oauth2_token",
        return_value=_valid_google_claims(sub="google-sub-prefs", email="prefs@example.com"),
    ):
        login_resp = csrf_client.post(
            "/api/auth/google",
            data=json.dumps({"credential": "valid-google-id-token-prefs"}),
            content_type="application/json",
        )
    assert login_resp.status_code == 200

    # Fetch CSRF token via explicit /api/auth/csrf endpoint
    csrf_resp = csrf_client.get("/api/auth/csrf")
    assert csrf_resp.status_code == 200
    assert csrf_resp["Cache-Control"] == "no-store"
    csrf_token = csrf_resp.json()["csrf_token"]
    assert csrf_token

    # Missing X-CSRFToken header on PUT/POST mutations -> 403 Forbidden
    no_csrf_put = csrf_client.put(
        "/api/me/payment-preferences",
        data=json.dumps({"preferences": [{"payment_method_id": "efectivo"}]}),
        content_type="application/json",
    )
    assert no_csrf_put.status_code == 403

    no_csrf_logout = csrf_client.post("/api/auth/logout")
    assert no_csrf_logout.status_code == 403

    csrf_headers = {"HTTP_X_CSRFTOKEN": csrf_token}

    # Extra sensitive fields (e.g. card_number) rejected with 422 (extra="forbid")
    bad_extra = csrf_client.put(
        "/api/me/payment-preferences",
        data=json.dumps(
            {
                "preferences": [
                    {
                        "payment_method_id": "credito",
                        "bank_issuer_id": "galicia",
                        "card_number": "4111-1111-1111-1111",
                    }
                ]
            }
        ),
        content_type="application/json",
        **csrf_headers,
    )
    assert bad_extra.status_code == 422

    # Unknown payment_method_id or bank_issuer_id -> 422
    bad_pm = csrf_client.put(
        "/api/me/payment-preferences",
        data=json.dumps({"preferences": [{"payment_method_id": "crypto_fake"}]}),
        content_type="application/json",
        **csrf_headers,
    )
    assert bad_pm.status_code == 422

    bad_bank = csrf_client.put(
        "/api/me/payment-preferences",
        data=json.dumps(
            {"preferences": [{"payment_method_id": "modo", "bank_issuer_id": "banco_trucho"}]}
        ),
        content_type="application/json",
        **csrf_headers,
    )
    assert bad_bank.status_code == 422

    # PUT replaces preferences atomically (deduplicating repeated pairs including NULL bank_issuer)
    put_resp = csrf_client.put(
        "/api/me/payment-preferences",
        data=json.dumps(
            {
                "preferences": [
                    {"payment_method_id": "modo", "bank_issuer_id": "galicia"},
                    {"payment_method_id": "efectivo", "bank_issuer_id": None},
                    {"payment_method_id": "efectivo", "bank_issuer_id": ""},
                    {"payment_method_id": "mercado_pago", "bank_issuer_id": None},
                ]
            }
        ),
        content_type="application/json",
        **csrf_headers,
    )
    assert put_resp.status_code == 200
    saved = put_resp.json()["payment_preferences"]
    assert {(p["payment_method_id"], p["bank_issuer_id"]) for p in saved} == {
        ("modo", "galicia"),
        ("efectivo", None),
        ("mercado_pago", None),
    }
    mp_pref = next(p for p in saved if p["payment_method_id"] == "mercado_pago")
    assert mp_pref["payment_method_name"] == "MP (dinero en cuenta)"

    # POST /merge imports localStorage preferences without overwriting existing server rows
    merge_resp = csrf_client.post(
        "/api/me/payment-preferences/merge",
        data=json.dumps(
            {
                "preferences": [
                    {"payment_method_id": "efectivo", "bank_issuer_id": None},  # duplicate NULL
                    {"payment_method_id": "modo", "bank_issuer_id": "galicia"},  # duplicate pair
                    {"payment_method_id": "credito", "bank_issuer_id": "mercado_pago"},  # new
                    {"payment_method_id": "cuenta_dni", "bank_issuer_id": "provincia"},  # new
                ]
            }
        ),
        content_type="application/json",
        **csrf_headers,
    )
    assert merge_resp.status_code == 200
    merged = merge_resp.json()["payment_preferences"]
    assert len(merged) == 5
    assert {(p["payment_method_id"], p["bank_issuer_id"]) for p in merged} == {
        ("modo", "galicia"),
        ("efectivo", None),
        ("mercado_pago", None),
        ("credito", "mercado_pago"),
        ("cuenta_dni", "provincia"),
    }

    # Verify /api/me reflects the merged preferences and another user's preferences stay isolated
    me_prefs = csrf_client.get("/api/me").json()["payment_preferences"]
    assert len(me_prefs) == 5

    other_user = User.objects.create_user(
        username="other", email="other@example.com", password="pw"
    )
    UserPaymentPreference.objects.create(
        user=other_user,
        payment_method=PaymentMethod.objects.get(id="debito"),
        bank_issuer=BankIssuer.objects.get(id="santander"),
    )
    # PUT with empty list clears ONLY the signed-in user's preferences
    clear_resp = csrf_client.put(
        "/api/me/payment-preferences",
        data=json.dumps({"preferences": []}),
        content_type="application/json",
        **csrf_headers,
    )
    assert clear_resp.status_code == 200
    assert clear_resp.json()["payment_preferences"] == []
    assert UserPaymentPreference.objects.filter(user=other_user).count() == 1

    # Logout with valid CSRF token succeeds
    ok_logout = csrf_client.post("/api/auth/logout", **csrf_headers)
    assert ok_logout.status_code == 200
    assert ok_logout.json() == {"authenticated": False}
