from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin
from django.contrib.gis.forms.widgets import OSMWidget
from django.db import models
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils import timezone

from apps.catalog.choices import BenefitType, DiscountStatus, format_valid_days_mask
from apps.catalog.models import BankIssuer, Chain, Discount, PaymentMethod, ScrapeRun, Store


class AmbaOSMWidget(OSMWidget):
    default_lon = -58.42
    default_lat = -34.60
    default_zoom = 11


class ModerationQueueFilter(admin.SimpleListFilter):
    title = "moderation queue"
    parameter_name = "moderation"

    def lookups(self, request: HttpRequest, model_admin: admin.ModelAdmin) -> list[tuple[str, str]]:
        return [("pending", "Pending review (hidden)")]

    def queryset(self, request: HttpRequest, queryset: QuerySet[Discount]) -> QuerySet[Discount]:
        if self.value() == "pending":
            return queryset.filter(status=DiscountStatus.HIDDEN_PENDING_REVIEW)
        return queryset


@admin.register(Chain)
class ChainAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "display_name",
        "store_type",
        "is_full_basket_chain",
        "is_single_store",
        "logo_key",
        "updated_at",
    )
    list_filter = ("store_type", "is_full_basket_chain", "is_single_store")
    search_fields = ("id", "display_name")
    ordering = ("display_name",)


@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = ("id", "display_name", "accent_hex", "icon_key", "sort_order")
    list_editable = ("sort_order",)
    search_fields = ("id", "display_name")
    ordering = ("sort_order", "display_name")


@admin.register(BankIssuer)
class BankIssuerAdmin(admin.ModelAdmin):
    list_display = ("id", "display_name", "short_name", "bcra_code", "modo_hub_id")
    search_fields = ("id", "display_name", "short_name", "bcra_code", "modo_hub_id")
    ordering = ("display_name",)


@admin.register(Store)
class StoreAdmin(GISModelAdmin):
    gis_widget = AmbaOSMWidget
    formfield_overrides = {models.URLField: {"assume_scheme": "https"}}
    list_display = (
        "name",
        "chain",
        "store_type",
        "store_format",
        "is_full_basket",
        "barrio",
        "zona_amba",
        "external_source",
    )
    list_filter = ("zona_amba", "store_type", "is_full_basket", "chain", "external_source")
    search_fields = ("name", "slug", "address", "barrio", "external_id")
    prepopulated_fields = {"slug": ("name",)}
    list_select_related = ("chain",)
    readonly_fields = ("id", "directions_url", "created_at", "updated_at")


@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    list_display = (
        "benefit_summary",
        "chain",
        "payment_method",
        "bank_issuer",
        "channel",
        "cap_amount_ars",
        "cap_period",
        "min_purchase_ars",
        "valid_days_display",
        "source",
        "status",
        "upvotes_count",
        "downvotes_count",
    )
    list_filter = (
        ModerationQueueFilter,
        "status",
        "source",
        "source_key",
        "benefit_type",
        "channel",
        "payment_method",
        "bank_issuer",
        "chain",
        "chain__store_type",
        "chain__is_single_store",
    )
    search_fields = (
        "chain__display_name",
        "chain__id",
        "source_key",
        "external_ref",
        "conditions",
        "eligibility_note",
    )
    list_select_related = ("chain", "payment_method", "bank_issuer", "submitted_by")
    autocomplete_fields = ("chain", "submitted_by")
    readonly_fields = ("id", "created_at", "updated_at")
    actions = ("approve_and_restore", "mark_expired", "reject_discounts")

    fieldsets = (
        (
            "Core Promo",
            {
                "fields": (
                    "chain",
                    "payment_method",
                    "bank_issuer",
                    "channel",
                    "source",
                    "source_key",
                    "status",
                    "submitted_by",
                    "external_ref",
                )
            },
        ),
        (
            "Benefit & Cap",
            {
                "fields": (
                    "benefit_type",
                    "percent_off",
                    "installments_count",
                    "cap_amount_ars",
                    "cap_period",
                    "min_purchase_ars",
                    "unified_cap_group",
                    "is_stackable",
                )
            },
        ),
        (
            "Schedule & Scope",
            {
                "fields": (
                    "valid_days_mask",
                    "valid_from",
                    "valid_until",
                    "applicable_categories",
                    "excluded_categories",
                    "card_scope",
                    "eligibility_note",
                    "conditions",
                )
            },
        ),
        (
            "Moderation & Audit",
            {
                "fields": (
                    "id",
                    "upvotes_count",
                    "downvotes_count",
                    "missed_runs_count",
                    "last_validated_at",
                    "last_scraped_at",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    @admin.display(description="Benefit")
    def benefit_summary(self, obj: Discount) -> str:
        if obj.benefit_type == BenefitType.INSTALLMENTS:
            return f"{obj.installments_count} cuotas"
        return f"{obj.percent_off}% ({obj.get_benefit_type_display()})"

    @admin.display(description="Valid days")
    def valid_days_display(self, obj: Discount) -> str:
        return format_valid_days_mask(obj.valid_days_mask)

    @admin.action(description="Approve and restore selected discounts to Active")
    def approve_and_restore(self, request: HttpRequest, queryset: QuerySet[Discount]) -> None:
        updated = queryset.update(
            status=DiscountStatus.ACTIVE,
            last_validated_at=timezone.now(),
        )
        self.message_user(request, f"{updated} discount(s) restored to active.")

    @admin.action(description="Mark selected discounts as Expired")
    def mark_expired(self, request: HttpRequest, queryset: QuerySet[Discount]) -> None:
        updated = queryset.update(status=DiscountStatus.EXPIRED)
        self.message_user(request, f"{updated} discount(s) marked as expired.")

    @admin.action(description="Reject selected discounts")
    def reject_discounts(self, request: HttpRequest, queryset: QuerySet[Discount]) -> None:
        updated = queryset.update(status=DiscountStatus.REJECTED)
        self.message_user(request, f"{updated} discount(s) rejected.")


@admin.register(ScrapeRun)
class ScrapeRunAdmin(admin.ModelAdmin):
    list_display = (
        "source_key",
        "run_type",
        "status",
        "started_at",
        "duration_display",
        "fetched_count",
        "created_count",
        "updated_count",
        "expired_count",
        "skipped_count",
    )
    list_filter = ("source_key", "run_type", "status")
    search_fields = ("source_key", "error_summary")
    date_hierarchy = "started_at"
    readonly_fields = (
        "id",
        "source_key",
        "run_type",
        "started_at",
        "finished_at",
        "status",
        "fetched_count",
        "created_count",
        "updated_count",
        "expired_count",
        "skipped_count",
        "error_summary",
        "created_at",
        "updated_at",
    )

    @admin.display(description="Duration")
    def duration_display(self, obj: ScrapeRun) -> str:
        if not obj.finished_at:
            return "—"
        seconds = (obj.finished_at - obj.started_at).total_seconds()
        return f"{seconds:.1f}s"
