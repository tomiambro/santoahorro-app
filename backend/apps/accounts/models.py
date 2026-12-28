import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import CheckConstraint, Q, UniqueConstraint

from apps.core.models import TimeStampedModel


class UserRole(models.TextChoices):
    """Phase 1 roles strictly exclude `vendedor` (introduced in Phase 2)."""

    COMPRADOR = "comprador", "Comprador"
    ADMIN = "admin", "Admin"


class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    google_sub = models.CharField(
        max_length=128,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
    )
    display_name = models.CharField(max_length=120, blank=True, default="")
    avatar_url = models.URLField(max_length=500, blank=True, default="")
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.COMPRADOR,
    )
    is_trusted_contributor = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            CheckConstraint(
                condition=Q(role__in=[UserRole.COMPRADOR, UserRole.ADMIN]),
                name="chk_user_role_phase1",
            ),
        ]

    def __str__(self) -> str:
        return self.display_name or self.email or self.username

    def save(self, *args, **kwargs) -> None:
        if self.google_sub == "":
            self.google_sub = None
        super().save(*args, **kwargs)


class UserPaymentPreference(TimeStampedModel):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="payment_preferences",
    )
    payment_method = models.ForeignKey(
        "catalog.PaymentMethod",
        on_delete=models.PROTECT,
        related_name="user_preferences",
    )
    bank_issuer = models.ForeignKey(
        "catalog.BankIssuer",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="user_preferences",
    )

    class Meta:
        ordering = ("payment_method__sort_order", "bank_issuer__display_name")
        constraints = [
            UniqueConstraint(
                fields=["user", "payment_method", "bank_issuer"],
                nulls_distinct=False,
                name="uniq_user_payment_pref_nulls_not_distinct",
            ),
        ]

    def __str__(self) -> str:
        if self.bank_issuer_id:
            return f"{self.user} · {self.payment_method_id} ({self.bank_issuer_id})"
        return f"{self.user} · {self.payment_method_id}"
