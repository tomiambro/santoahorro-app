from django.contrib import admin

from apps.shopping.models import ShoppingListItem


@admin.register(ShoppingListItem)
class ShoppingListItemAdmin(admin.ModelAdmin):
    list_display = ("text", "user", "category", "is_checked", "position", "updated_at")
    list_filter = ("category", "is_checked")
    search_fields = ("text", "user__email", "user__username")
    list_select_related = ("user",)
    autocomplete_fields = ("user",)
    readonly_fields = ("id", "created_at", "updated_at")
