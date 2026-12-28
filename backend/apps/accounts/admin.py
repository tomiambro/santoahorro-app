from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db import models

from apps.accounts.models import User, UserPaymentPreference


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    formfield_overrides = {models.URLField: {"assume_scheme": "https"}}
    list_display = (
        "email",
        "username",
        "display_name",
        "role",
        "is_trusted_contributor",
        "is_staff",
        "is_active",
        "created_at",
    )
    list_filter = ("role", "is_trusted_contributor", "is_staff", "is_superuser", "is_active")
    search_fields = ("email", "username", "display_name", "google_sub")
    ordering = ("-created_at",)
    readonly_fields = ("id", "created_at", "updated_at", "last_login", "date_joined")

    fieldsets = (
        *BaseUserAdmin.fieldsets,
        (
            "santoahorro.ar Profile",
            {
                "fields": (
                    "id",
                    "google_sub",
                    "display_name",
                    "avatar_url",
                    "role",
                    "is_trusted_contributor",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )
    add_fieldsets = (
        *BaseUserAdmin.add_fieldsets,
        (
            "santoahorro.ar Profile",
            {
                "fields": (
                    "email",
                    "display_name",
                    "role",
                    "is_trusted_contributor",
                )
            },
        ),
    )


@admin.register(UserPaymentPreference)
class UserPaymentPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "payment_method", "bank_issuer", "created_at")
    list_filter = ("payment_method", "bank_issuer")
    search_fields = ("user__email", "user__username", "payment_method__id", "bank_issuer__id")
    list_select_related = ("user", "payment_method", "bank_issuer")
    autocomplete_fields = ("user",)
    readonly_fields = ("id", "created_at", "updated_at")
