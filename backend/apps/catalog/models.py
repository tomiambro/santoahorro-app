from datetime import date
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import CheckConstraint, F, Index, Q, UniqueConstraint
from django.utils import timezone

from apps.catalog.choices import (
    DEFAULT_FULL_BASKET_STORE_TYPES,
    STORE_TYPE_DEFAULT_CATEGORIES,
    BenefitType,
    CapPeriod,
    CategorySlug,
    DiscountSource,
    DiscountStatus,
    PromoChannel,
    ScrapeRunStatus,
    ScrapeRunType,
    StoreType,
    WeekdayBit,
    ZonaAmba,
)
from apps.core.models import TimeStampedModel

ARGENTINA_TZ = ZoneInfo("America/Argentina/Buenos_Aires")


class Chain(models.Model):
    id = models.SlugField(primary_key=True, max_length=180)
    display_name = models.CharField(max_length=160)
    logo_key = models.CharField(max_length=64, blank=True, default="")
    store_type = models.CharField(
        max_length=24,
        choices=StoreType.choices,
        default=StoreType.SUPERMERCADO,
        db_index=True,
    )
    is_full_basket_chain = models.BooleanField(default=True, db_index=True)
    is_single_store = models.BooleanField(
        default=False,
        db_index=True,
        help_text="True when auto-created as a 1:1 wrapper for an independent store.",
    )
    default_categories = ArrayField(
        models.CharField(max_length=24, choices=CategorySlug.choices),
        default=list,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("display_name",)

    def __str__(self) -> str:
        return self.display_name

    def save(self, *args, **kwargs) -> None:
        if not self.default_categories and self.store_type:
            self.default_categories = list(STORE_TYPE_DEFAULT_CATEGORIES.get(self.store_type, []))
        super().save(*args, **kwargs)


class Store(TimeStampedModel):
    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True)
    chain = models.ForeignKey(
        Chain,
        on_delete=models.CASCADE,
        blank=True,
        related_name="stores",
    )
    store_format = models.CharField(
        max_length=60,
        blank=True,
        default="",
        help_text="Optional subtype such as Express, Market, Hiper, or Maxi.",
    )
    store_type = models.CharField(
        max_length=24,
        choices=StoreType.choices,
        db_index=True,
    )
    is_full_basket = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Eligible for 'Comprá en un solo lugar' on Hoy Section 3.",
    )
    default_categories = ArrayField(
        models.CharField(max_length=24, choices=CategorySlug.choices),
        default=list,
        blank=True,
    )
    address = models.CharField(max_length=240)
    barrio = models.CharField(max_length=100, db_index=True)
    zona_amba = models.CharField(
        max_length=20,
        choices=ZonaAmba.choices,
        db_index=True,
    )
    location = gis_models.PointField(srid=4326, geography=True, spatial_index=True)
    google_maps_url = models.URLField(max_length=500, blank=True, default="")
    external_source = models.CharField(max_length=40, blank=True, default="")
    external_id = models.CharField(max_length=120, blank=True, default="")

    class Meta:
        ordering = ("name",)
        indexes = [
            Index(
                fields=["zona_amba", "barrio", "store_type"],
                name="idx_store_area_type",
            ),
            Index(fields=["chain"], name="idx_store_chain"),
            Index(fields=["is_full_basket"], name="idx_store_full_basket"),
        ]
        constraints = [
            UniqueConstraint(
                fields=["external_source", "external_id"],
                condition=~Q(external_source="") & ~Q(external_id=""),
                name="uniq_store_external_ref",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.barrio})"

    @property
    def directions_url(self) -> str:
        if self.google_maps_url:
            return self.google_maps_url
        return (
            "https://www.google.com/maps/search/?api=1&query="
            f"{self.location.y:.6f},{self.location.x:.6f}"
        )

    def save(self, *args, **kwargs) -> None:
        if not self.default_categories and self.store_type:
            self.default_categories = list(STORE_TYPE_DEFAULT_CATEGORIES.get(self.store_type, []))
        if self._state.adding and not self.is_full_basket:
            self.is_full_basket = self.store_type in DEFAULT_FULL_BASKET_STORE_TYPES
        if self.chain_id is None:
            chain, _ = Chain.objects.get_or_create(
                id=self.slug,
                defaults={
                    "display_name": self.name,
                    "store_type": self.store_type,
                    "is_full_basket_chain": self.is_full_basket,
                    "default_categories": list(self.default_categories),
                    "is_single_store": True,
                },
            )
            self.chain = chain
        super().save(*args, **kwargs)


class PaymentMethod(models.Model):
    id = models.SlugField(primary_key=True, max_length=32)
    display_name = models.CharField(max_length=60)
    accent_hex = models.CharField(max_length=7)
    icon_key = models.CharField(max_length=40)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("sort_order", "display_name")

    def __str__(self) -> str:
        return self.display_name


class BankIssuer(models.Model):
    id = models.SlugField(primary_key=True, max_length=40)
    display_name = models.CharField(max_length=80)
    short_name = models.CharField(max_length=40)
    bcra_code = models.CharField(max_length=8, unique=True, null=True, blank=True)
    modo_hub_id = models.CharField(max_length=40, unique=True, null=True, blank=True)

    class Meta:
        ordering = ("display_name",)

    def __str__(self) -> str:
        return self.display_name

    def save(self, *args, **kwargs) -> None:
        if self.bcra_code == "":
            self.bcra_code = None
        if self.modo_hub_id == "":
            self.modo_hub_id = None
        super().save(*args, **kwargs)


class Discount(TimeStampedModel):
    chain = models.ForeignKey(
        Chain,
        on_delete=models.CASCADE,
        related_name="discounts",
    )
    payment_method = models.ForeignKey(
        PaymentMethod,
        on_delete=models.PROTECT,
        related_name="discounts",
    )
    bank_issuer = models.ForeignKey(
        BankIssuer,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="discounts",
    )
    benefit_type = models.CharField(
        max_length=24,
        choices=BenefitType.choices,
        default=BenefitType.CASHBACK,
    )
    percent_off = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
    )
    installments_count = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(36)],
    )
    cap_amount_ars = models.PositiveIntegerField(null=True, blank=True)
    cap_period = models.CharField(
        max_length=20,
        choices=CapPeriod.choices,
        null=True,
        blank=True,
    )
    min_purchase_ars = models.PositiveIntegerField(null=True, blank=True)
    unified_cap_group = models.CharField(max_length=80, blank=True, default="")
    channel = models.CharField(
        max_length=16,
        choices=PromoChannel.choices,
        default=PromoChannel.INSTORE,
    )
    valid_days_mask = models.PositiveSmallIntegerField(
        default=WeekdayBit.ALL_DAYS,
        validators=[MinValueValidator(1), MaxValueValidator(WeekdayBit.ALL_DAYS)],
        help_text="7-bit weekday mask (Mon=1 .. Sun=64; 127 = Todos los días).",
    )
    valid_from = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    applicable_categories = ArrayField(
        models.CharField(max_length=24, choices=CategorySlug.choices),
        null=True,
        blank=True,
        help_text="Null inherits the chain's default_categories.",
    )
    excluded_categories = ArrayField(
        models.CharField(max_length=24, choices=CategorySlug.choices),
        default=list,
        blank=True,
    )
    is_stackable = models.BooleanField(null=True, blank=True)
    card_scope = models.CharField(max_length=120, blank=True, default="")
    eligibility_note = models.CharField(max_length=160, blank=True, default="")
    conditions = models.CharField(max_length=280, blank=True, default="")
    source = models.CharField(
        max_length=16,
        choices=DiscountSource.choices,
        default=DiscountSource.VECINOS,
        db_index=True,
    )
    status = models.CharField(
        max_length=24,
        choices=DiscountStatus.choices,
        default=DiscountStatus.ACTIVE,
        db_index=True,
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="submitted_discounts",
    )
    external_ref = models.CharField(max_length=160, null=True, blank=True)
    source_key = models.CharField(max_length=64, blank=True, default="", db_index=True)
    missed_runs_count = models.PositiveSmallIntegerField(default=0)
    upvotes_count = models.PositiveIntegerField(default=0)
    downvotes_count = models.PositiveIntegerField(default=0)
    last_validated_at = models.DateTimeField(null=True, blank=True)
    last_scraped_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-percent_off", "-created_at")
        indexes = [
            Index(
                fields=["chain", "payment_method", "bank_issuer", "-percent_off"],
                condition=Q(status=DiscountStatus.ACTIVE),
                name="idx_discount_active_ranking",
            ),
            Index(
                fields=["valid_days_mask", "channel", "benefit_type"],
                condition=Q(status=DiscountStatus.ACTIVE),
                name="idx_discount_active_schedule",
            ),
            Index(
                fields=["status", "source"],
                name="idx_discount_status_source",
            ),
            Index(
                fields=["source_key", "status"],
                name="idx_discount_source_key_status",
            ),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(source__in=[DiscountSource.OFICIAL, DiscountSource.VECINOS]),
                name="chk_discount_source_phase1",
            ),
            CheckConstraint(
                condition=Q(valid_days_mask__gte=1, valid_days_mask__lte=WeekdayBit.ALL_DAYS),
                name="chk_discount_valid_days_mask",
            ),
            CheckConstraint(
                condition=Q(percent_off__isnull=True) | Q(percent_off__gte=1, percent_off__lte=100),
                name="chk_discount_percent_range",
            ),
            CheckConstraint(
                condition=Q(installments_count__isnull=True)
                | Q(installments_count__gte=1, installments_count__lte=36),
                name="chk_discount_installments_range",
            ),
            CheckConstraint(
                condition=Q(min_purchase_ars__isnull=True) | Q(min_purchase_ars__gte=1),
                name="chk_discount_min_purchase_positive",
            ),
            CheckConstraint(
                condition=(
                    Q(
                        benefit_type=BenefitType.INSTALLMENTS,
                        installments_count__isnull=False,
                        installments_count__gte=1,
                    )
                )
                | (~Q(benefit_type=BenefitType.INSTALLMENTS) & Q(percent_off__isnull=False)),
                name="chk_discount_benefit_fields",
            ),
            CheckConstraint(
                condition=Q(valid_from__isnull=True)
                | Q(valid_until__isnull=True)
                | Q(valid_until__gte=F("valid_from")),
                name="chk_discount_valid_date_order",
            ),
            UniqueConstraint(
                fields=["chain", "external_ref"],
                condition=Q(external_ref__isnull=False) & ~Q(external_ref=""),
                name="uniq_discount_chain_external_ref",
            ),
        ]

    def __str__(self) -> str:
        headline = (
            f"{self.installments_count} cuotas"
            if self.benefit_type == BenefitType.INSTALLMENTS
            else f"{self.percent_off}%"
        )
        bank = f" {self.bank_issuer_id}" if self.bank_issuer_id else ""
        return f"{headline} {self.payment_method_id}{bank} @ {self.chain.display_name}"

    def save(self, *args, **kwargs) -> None:
        if self.external_ref == "":
            self.external_ref = None
        super().save(*args, **kwargs)

    def clean(self) -> None:
        super().clean()
        if self.benefit_type == BenefitType.INSTALLMENTS:
            if not self.installments_count:
                raise ValidationError(
                    {"installments_count": "Installment promos require installments_count >= 1."}
                )
        elif self.percent_off is None:
            raise ValidationError(
                {"percent_off": "Cashback and instant discount promos require percent_off."}
            )
        if self.valid_from and self.valid_until and self.valid_until < self.valid_from:
            raise ValidationError({"valid_until": "valid_until must be on or after valid_from."})

    def effective_categories(self) -> set[str]:
        base = (
            set(self.applicable_categories)
            if self.applicable_categories is not None
            else set(self.chain.default_categories)
        )
        return base - set(self.excluded_categories or ())

    def applies_to_category(self, category: str) -> bool:
        return category in self.effective_categories()

    def is_valid_on(self, target_date: date | None = None) -> bool:
        if self.status != DiscountStatus.ACTIVE:
            return False
        local_date = (
            timezone.now().astimezone(ARGENTINA_TZ).date() if target_date is None else target_date
        )
        if self.valid_from and local_date < self.valid_from:
            return False
        if self.valid_until and local_date > self.valid_until:
            return False
        return bool(self.valid_days_mask & (1 << local_date.weekday()))


class ScrapeRun(TimeStampedModel):
    """Observability record for each Oficial store-seeder or promo-scraper execution."""

    source_key = models.CharField(max_length=64, db_index=True)
    run_type = models.CharField(
        max_length=16,
        choices=ScrapeRunType.choices,
        default=ScrapeRunType.PROMOS,
    )
    started_at = models.DateTimeField(default=timezone.now, db_index=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=16,
        choices=ScrapeRunStatus.choices,
        default=ScrapeRunStatus.RUNNING,
        db_index=True,
    )
    fetched_count = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    updated_count = models.PositiveIntegerField(default=0)
    expired_count = models.PositiveIntegerField(default=0)
    skipped_count = models.PositiveIntegerField(default=0)
    error_summary = models.TextField(blank=True, default="")

    class Meta:
        ordering = ("-started_at",)
        indexes = [
            Index(fields=["source_key", "-started_at"], name="idx_scraperun_source_started"),
        ]

    def __str__(self) -> str:
        return f"{self.source_key} ({self.status}) @ {self.started_at:%Y-%m-%d %H:%M}"
