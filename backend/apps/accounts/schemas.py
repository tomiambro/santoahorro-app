from uuid import UUID

from ninja import Schema
from pydantic import ConfigDict, Field


class ErrorResponse(Schema):
    detail: str


class GoogleAuthRequest(Schema):
    model_config = ConfigDict(extra="forbid")

    credential: str = Field(min_length=10, max_length=8192)
    nonce: str | None = Field(default=None, max_length=256)


class UserProfileOut(Schema):
    id: UUID
    email: str
    display_name: str
    avatar_url: str
    role: str
    is_trusted_contributor: bool


class PaymentPreferenceOut(Schema):
    payment_method_id: str
    payment_method_name: str
    accent_hex: str
    icon_key: str
    bank_issuer_id: str | None
    bank_issuer_name: str | None
    bank_issuer_short_name: str | None


class MeResponse(Schema):
    authenticated: bool
    user: UserProfileOut | None
    payment_preferences: list[PaymentPreferenceOut]


class GoogleAuthResponse(Schema):
    authenticated: bool
    created: bool
    user: UserProfileOut
    payment_preferences: list[PaymentPreferenceOut]


class LogoutResponse(Schema):
    authenticated: bool


class CsrfTokenResponse(Schema):
    csrf_token: str


class PaymentPreferenceInput(Schema):
    model_config = ConfigDict(extra="forbid")

    payment_method_id: str = Field(min_length=1, max_length=32)
    bank_issuer_id: str | None = Field(default=None, max_length=40)


class PaymentPreferencesWriteRequest(Schema):
    model_config = ConfigDict(extra="forbid")

    preferences: list[PaymentPreferenceInput] = Field(default_factory=list, max_length=50)


class PaymentPreferencesResponse(Schema):
    payment_preferences: list[PaymentPreferenceOut]
