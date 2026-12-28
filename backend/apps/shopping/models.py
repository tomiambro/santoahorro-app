from django.conf import settings
from django.db import models
from django.db.models import Index

from apps.catalog.choices import CategorySlug
from apps.core.models import TimeStampedModel


class ShoppingListItem(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="shopping_list_items",
    )
    text = models.CharField(max_length=200)
    category = models.CharField(
        max_length=24,
        choices=CategorySlug.choices,
        null=True,
        blank=True,
    )
    is_checked = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("is_checked", "position", "created_at")
        indexes = [
            Index(
                fields=["user", "is_checked", "position"],
                name="idx_shopping_user_state_pos",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.text} ({self.category or 'sin categoría'})"
