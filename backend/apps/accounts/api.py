from django.conf import settings
from django.contrib.auth import login, logout
from django.http import HttpRequest, HttpResponse
from django.middleware.csrf import get_token
from ninja import Router, Status

from apps.accounts.auth import active_session_auth
from apps.accounts.schemas import (
    CsrfTokenResponse,
    ErrorResponse,
    GoogleAuthRequest,
    GoogleAuthResponse,
    LogoutResponse,
    MeResponse,
    PaymentPreferencesResponse,
    PaymentPreferencesWriteRequest,
)
from apps.accounts.services import (
    AccountDisabledError,
    GoogleAuthConfigError,
    GoogleAuthError,
    enqueue_auth_telemetry,
    list_user_payment_preferences,
    merge_user_payment_preferences,
    replace_user_payment_preferences,
    serialize_user_profile,
    upsert_google_user,
    validate_preference_pairs,
    verify_google_id_token,
)
from apps.core.network import get_client_ip
from apps.core.ratelimit import check_rate_limit

router = Router(tags=["accounts"])

_AUTH_BACKEND = "django.contrib.auth.backends.ModelBackend"


def _set_no_store(response: HttpResponse) -> None:
    response["Cache-Control"] = "no-store"


@router.get("/auth/csrf", response=CsrfTokenResponse)
def auth_csrf(request: HttpRequest, response: HttpResponse):
    """Explicit opt-in endpoint to ensure a CSRF cookie/token is available for SPA mutations."""
    _set_no_store(response)
    return {"csrf_token": get_token(request)}


@router.post(
    "/auth/google",
    response={
        200: GoogleAuthResponse,
        401: ErrorResponse,
        403: ErrorResponse,
        429: ErrorResponse,
        503: ErrorResponse,
    },
)
def auth_google(request: HttpRequest, response: HttpResponse, body: GoogleAuthRequest):
    """Verify a Google ID token, upsert User, and issue an HttpOnly Valkey session cookie."""
    _set_no_store(response)
    client_id = get_client_ip(request) or "anonymous"
    rl = check_rate_limit(
        scope="auth_google",
        identifier=client_id,
        limit=settings.AUTH_GOOGLE_RATE_LIMIT,
        window_seconds=60,
    )
    if not rl.allowed:
        response["Retry-After"] = str(rl.retry_after)
        return Status(
            429,
            ErrorResponse(detail="Too many sign-in attempts. Please wait a minute and try again."),
        )

    try:
        identity = verify_google_id_token(body.credential, expected_nonce=body.nonce)
        user, created = upsert_google_user(identity)
    except GoogleAuthConfigError as exc:
        return Status(503, ErrorResponse(detail=str(exc)))
    except GoogleAuthError as exc:
        return Status(401, ErrorResponse(detail=str(exc)))
    except AccountDisabledError as exc:
        return Status(403, ErrorResponse(detail=str(exc)))

    login(request, user, backend=_AUTH_BACKEND)
    enqueue_auth_telemetry(user.id, created=created)

    return {
        "authenticated": True,
        "created": created,
        "user": serialize_user_profile(user),
        "payment_preferences": list_user_payment_preferences(user),
    }


@router.post(
    "/auth/logout",
    auth=active_session_auth,
    response={200: LogoutResponse, 401: ErrorResponse},
)
def auth_logout(request: HttpRequest, response: HttpResponse):
    """Flush the Valkey session immediately and clear the session cookie."""
    _set_no_store(response)
    logout(request)
    return {"authenticated": False}


@router.get("/me", response=MeResponse)
def get_me(request: HttpRequest, response: HttpResponse):
    """Anonymous-safe profile endpoint: never sets a session cookie for anonymous callers."""
    _set_no_store(response)
    if settings.SESSION_COOKIE_NAME not in request.COOKIES:
        return {
            "authenticated": False,
            "user": None,
            "payment_preferences": [],
        }

    user = request.user
    if not user.is_authenticated:
        return {
            "authenticated": False,
            "user": None,
            "payment_preferences": [],
        }
    if not user.is_active:
        logout(request)
        return {
            "authenticated": False,
            "user": None,
            "payment_preferences": [],
        }

    return {
        "authenticated": True,
        "user": serialize_user_profile(user),
        "payment_preferences": list_user_payment_preferences(user),
    }


@router.put(
    "/me/payment-preferences",
    auth=active_session_auth,
    response={200: PaymentPreferencesResponse, 401: ErrorResponse, 422: ErrorResponse},
)
def put_payment_preferences(
    request: HttpRequest,
    response: HttpResponse,
    body: PaymentPreferencesWriteRequest,
):
    """Atomically replace the authenticated user's saved 2-level payment preferences."""
    _set_no_store(response)
    try:
        pairs = validate_preference_pairs(
            [(item.payment_method_id, item.bank_issuer_id) for item in body.preferences]
        )
    except ValueError as exc:
        return Status(422, ErrorResponse(detail=str(exc)))

    updated = replace_user_payment_preferences(request.auth, pairs)
    return {"payment_preferences": updated}


@router.post(
    "/me/payment-preferences/merge",
    auth=active_session_auth,
    response={200: PaymentPreferencesResponse, 401: ErrorResponse, 422: ErrorResponse},
)
def merge_payment_preferences(
    request: HttpRequest,
    response: HttpResponse,
    body: PaymentPreferencesWriteRequest,
):
    """Merge anonymous localStorage payment preferences into the user's saved server set."""
    _set_no_store(response)
    try:
        pairs = validate_preference_pairs(
            [(item.payment_method_id, item.bank_issuer_id) for item in body.preferences]
        )
    except ValueError as exc:
        return Status(422, ErrorResponse(detail=str(exc)))

    merged = merge_user_payment_preferences(request.auth, pairs)
    return {"payment_preferences": merged}
