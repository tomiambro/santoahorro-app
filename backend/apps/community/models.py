from django.conf import settings
from django.db import models
from django.db.models import CheckConstraint, Q, UniqueConstraint

from apps.core.models import TimeStampedModel


class VoteValue(models.IntegerChoices):
    UP = 1, "Disponible"
    DOWN = -1, "No disponible"


class DiscountVote(TimeStampedModel):
    discount = models.ForeignKey(
        "catalog.Discount",
        on_delete=models.CASCADE,
        related_name="votes",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="discount_votes",
    )
    vote = models.SmallIntegerField(choices=VoteValue.choices)

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["discount", "user"],
                name="uniq_discount_vote_per_user",
            ),
            CheckConstraint(
                condition=Q(vote__in=[VoteValue.UP, VoteValue.DOWN]),
                name="chk_discount_vote_value",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user} -> {self.discount_id} ({self.vote:+d})"
