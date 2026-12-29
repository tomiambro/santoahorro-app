from django.contrib import admin

from apps.community.models import DiscountVote


@admin.register(DiscountVote)
class DiscountVoteAdmin(admin.ModelAdmin):
    list_display = ("discount", "user", "vote", "created_at", "updated_at")
    list_filter = ("vote",)
    search_fields = ("user__email", "discount__chain__display_name", "discount__external_ref")
    list_select_related = ("discount", "discount__chain", "user")
    autocomplete_fields = ("discount", "user")
    readonly_fields = ("id", "created_at", "updated_at")
