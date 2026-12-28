import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction

from apps.accounts.models import User, UserPaymentPreference, UserRole
from apps.catalog.models import BankIssuer, PaymentMethod


@pytest.mark.django_db
def test_user_role_defaults_and_payment_pref_nulls_not_distinct() -> None:
    user = User.objects.create_user(
        username="compradora",
        email="compradora@example.com",
        password="test-password-123!",
    )
    assert user.role == UserRole.COMPRADOR
    assert user.is_trusted_contributor is False

    efectivo = PaymentMethod.objects.get(id="efectivo")
    modo = PaymentMethod.objects.get(id="modo")
    galicia = BankIssuer.objects.get(id="galicia")
    santander = BankIssuer.objects.get(id="santander")

    UserPaymentPreference.objects.create(user=user, payment_method=efectivo, bank_issuer=None)
    with pytest.raises(IntegrityError), transaction.atomic():
        UserPaymentPreference.objects.create(user=user, payment_method=efectivo, bank_issuer=None)

    UserPaymentPreference.objects.create(user=user, payment_method=modo, bank_issuer=galicia)
    UserPaymentPreference.objects.create(user=user, payment_method=modo, bank_issuer=santander)
    with pytest.raises(IntegrityError), transaction.atomic():
        UserPaymentPreference.objects.create(user=user, payment_method=modo, bank_issuer=galicia)

    assert user.payment_preferences.count() == 3


@pytest.mark.django_db
def test_user_phase1_role_constraint_and_google_sub_normalization() -> None:
    u1 = User.objects.create_user(
        username="googleblank1",
        email="googleblank1@example.com",
        password="test-password-123!",
        google_sub="",
    )
    u2 = User.objects.create_user(
        username="googleblank2",
        email="googleblank2@example.com",
        password="test-password-123!",
        google_sub="",
    )
    u1.refresh_from_db()
    u2.refresh_from_db()
    assert u1.google_sub is None
    assert u2.google_sub is None

    u1.role = "vendedor"
    with pytest.raises(ValidationError):
        u1.full_clean()

    with pytest.raises(IntegrityError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(
            "UPDATE accounts_user SET role = %s WHERE id = %s",
            ["vendedor", str(u1.id)],
        )
