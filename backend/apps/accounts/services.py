import hmac
import logging
import uuid
from dataclasses import dataclass
from typing import Any

from django.conf import settings
from django.db import transaction
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from apps.accounts.models import User, UserPaymentPreference, UserRole
from apps.analytics.tasks import record_auth_event
from apps.catalog.models import BankIssuer, PaymentMethod

logger = logging.getLogger(__name__)

_VALID_GOOGLE_ISSUERS = frozenset({"accounts.google.com", "https://accounts.google.com"})


class GoogleAuthError(Exception):
    """Raised when a Google ID token fails cryptographic or claim validation."""


class GoogleAuthConfigError(Exception):
    """Raised when GOOGLE_OAUTH_CLIENT_ID is not configured on the backend."""


class AccountDisabledError(Exception):
    """Raised when a deactivated user attempts to sign in."""


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str
    email: str
    display_name: str
    avatar_url: str


def verify_google_id_token(
    credential: str,
    *,
    expected_nonce: str | None = None,
) -> GoogleIdentity:
    """Verify a Google Identity Services ID token and extract canonical profile claims."""
    client_id = (getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "") or "").strip()
    if not client_id:
        raise GoogleAuthConfigError("Google Sign-In is not configured on the server.")

    try:
        idinfo: dict[str, Any] = google_id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            audience=client_id,
        )
    except Exception as exc:  # noqa: BLE001 — surface any google-auth verification failure as 401
        raise GoogleAuthError("Invalid or expired Google credential.") from exc

    issuer = str(idinfo.get("iss") or "")
    if issuer not in _VALID_GOOGLE_ISSUERS:
        raise GoogleAuthError("Invalid Google token issuer.")

    aud = str(idinfo.get("aud") or "")
    if not hmac.compare_digest(aud, client_id):
        raise GoogleAuthError("Invalid Google token audience.")

    sub = str(idinfo.get("sub") or "").strip()
    email = str(idinfo.get("email") or "").strip().lower()
    email_verified = idinfo.get("email_verified")
    if not sub or not email or email_verified is not True:
        raise GoogleAuthError("Google account must provide a verified email address.")

    if expected_nonce is not None:
        token_nonce = str(idinfo.get("nonce") or "")
        if not token_nonce or not hmac.compare_digest(token_nonce, expected_nonce):
            raise GoogleAuthError("Google token nonce mismatch.")

    display_name = str(idinfo.get("name") or email.split("@", 1)[0]).strip()[:120]
    avatar_url = str(idinfo.get("picture") or "").strip()[:500]
    if avatar_url and not avatar_url.startswith(("https://", "http://")):
        avatar_url = ""

    return GoogleIdentity(
        sub=sub,
        email=email,
        display_name=display_name,
        avatar_url=avatar_url,
    )


def upsert_google_user(identity: GoogleIdentity) -> tuple[User, bool]:
    """Create or update a Comprador user from verified Google claims."""
    with transaction.atomic():
        user = User.objects.select_for_update().filter(google_sub=identity.sub).first()
        created = False

        if user is None:
            by_email = User.objects.select_for_update().filter(email__iexact=identity.email).first()
            if by_email is not None:
                if by_email.google_sub and by_email.google_sub != identity.sub:
                    raise GoogleAuthError("This email is already linked to another Google account.")
                user = by_email
                user.google_sub = identity.sub
            else:
                user = User(
                    username=f"g_{uuid.uuid4().hex[:16]}",
                    email=identity.email,
                    google_sub=identity.sub,
                    display_name=identity.display_name,
                    avatar_url=identity.avatar_url,
                    role=UserRole.COMPRADOR,
                )
                user.set_unusable_password()
                user.save()
                created = True

        if not user.is_active:
            raise AccountDisabledError("This account has been disabled.")

        if not created:
            update_fields: list[str] = []
            if user.google_sub != identity.sub:
                user.google_sub = identity.sub
                update_fields.append("google_sub")
            if identity.display_name and user.display_name != identity.display_name:
                user.display_name = identity.display_name
                update_fields.append("display_name")
            if identity.avatar_url and user.avatar_url != identity.avatar_url:
                user.avatar_url = identity.avatar_url
                update_fields.append("avatar_url")
            if (
                user.email.lower() != identity.email
                and not User.objects.filter(email__iexact=identity.email)
                .exclude(id=user.id)
                .exists()
            ):
                user.email = identity.email
                update_fields.append("email")
            if update_fields:
                update_fields.append("updated_at")
                user.save(update_fields=update_fields)

    return user, created


def enqueue_auth_telemetry(user_id: uuid.UUID, *, created: bool) -> None:
    """Safely enqueue non-PII auth telemetry without ever failing the login response."""
    events = ["user_registered", "user_login"] if created else ["user_login"]
    user_id_str = str(user_id)

    def _dispatch() -> None:
        for event_type in events:
            try:
                record_auth_event.delay(event_type, user_id_str)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed to enqueue %s event: %s", event_type, exc)

    transaction.on_commit(_dispatch)


def serialize_user_profile(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name or user.username,
        "avatar_url": user.avatar_url,
        "role": user.role,
        "is_trusted_contributor": user.is_trusted_contributor,
    }


def list_user_payment_preferences(user: User) -> list[dict[str, Any]]:
    rows = (
        UserPaymentPreference.objects.filter(user=user)
        .select_related("payment_method", "bank_issuer")
        .order_by("payment_method__sort_order", "bank_issuer__display_name", "id")
    )
    return [
        {
            "payment_method_id": row.payment_method_id,
            "payment_method_name": row.payment_method.display_name,
            "accent_hex": row.payment_method.accent_hex,
            "icon_key": row.payment_method.icon_key,
            "bank_issuer_id": row.bank_issuer_id,
            "bank_issuer_name": row.bank_issuer.display_name if row.bank_issuer else None,
            "bank_issuer_short_name": row.bank_issuer.short_name if row.bank_issuer else None,
        }
        for row in rows
    ]


def validate_preference_pairs(
    raw_items: list[tuple[str, str | None]],
) -> list[tuple[str, str | None]]:
    """Normalize, deduplicate, and validate 2-level preference pairs against catalog tables."""
    normalized: list[tuple[str, str | None]] = []
    seen: set[tuple[str, str | None]] = set()

    for pm_raw, bank_raw in raw_items:
        pm_id = pm_raw.strip().lower()
        bank_id = (
            bank_raw.strip().lower() if isinstance(bank_raw, str) and bank_raw.strip() else None
        )
        pair = (pm_id, bank_id)
        if pair not in seen:
            seen.add(pair)
            normalized.append(pair)

    if not normalized:
        return []

    pm_ids = {pm for pm, _ in normalized}
    valid_pms = set(PaymentMethod.objects.filter(id__in=pm_ids).values_list("id", flat=True))
    unknown_pms = sorted(pm_ids - valid_pms)
    if unknown_pms:
        raise ValueError(f"Unknown payment_method_id: {', '.join(unknown_pms)}.")

    bank_ids = {bank for _, bank in normalized if bank is not None}
    if bank_ids:
        valid_banks = set(BankIssuer.objects.filter(id__in=bank_ids).values_list("id", flat=True))
        unknown_banks = sorted(bank_ids - valid_banks)
        if unknown_banks:
            raise ValueError(f"Unknown bank_issuer_id: {', '.join(unknown_banks)}.")

    return normalized


def replace_user_payment_preferences(
    user: User,
    pairs: list[tuple[str, str | None]],
) -> list[dict[str, Any]]:
    """Atomically replace a user's saved 2-level payment preferences."""
    desired = set(pairs)
    with transaction.atomic():
        existing_rows = list(
            UserPaymentPreference.objects.filter(user=user).values_list(
                "id", "payment_method_id", "bank_issuer_id"
            )
        )
        to_delete = [
            row_id for row_id, pm_id, bank_id in existing_rows if (pm_id, bank_id) not in desired
        ]
        if to_delete:
            UserPaymentPreference.objects.filter(id__in=to_delete).delete()

        existing_pairs = {(pm_id, bank_id) for _, pm_id, bank_id in existing_rows}
        to_create = [
            UserPaymentPreference(user=user, payment_method_id=pm_id, bank_issuer_id=bank_id)
            for pm_id, bank_id in pairs
            if (pm_id, bank_id) not in existing_pairs
        ]
        if to_create:
            UserPaymentPreference.objects.bulk_create(to_create, ignore_conflicts=True)

    return list_user_payment_preferences(user)


def merge_user_payment_preferences(
    user: User,
    pairs: list[tuple[str, str | None]],
) -> list[dict[str, Any]]:
    """Import anonymous localStorage preferences without overwriting existing saved rows."""
    if pairs:
        with transaction.atomic():
            rows = [
                UserPaymentPreference(user=user, payment_method_id=pm_id, bank_issuer_id=bank_id)
                for pm_id, bank_id in pairs
            ]
            UserPaymentPreference.objects.bulk_create(rows, ignore_conflicts=True)

    return list_user_payment_preferences(user)
