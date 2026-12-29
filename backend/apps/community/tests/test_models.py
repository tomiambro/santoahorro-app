import pytest
from django.contrib.gis.geos import Point
from django.db import IntegrityError, transaction

from apps.accounts.models import User
from apps.catalog.choices import DiscountSource, StoreType, ZonaAmba
from apps.catalog.models import Discount, PaymentMethod, Store
from apps.community.models import DiscountVote, VoteValue


@pytest.mark.django_db
def test_discount_vote_constraints() -> None:
    user = User.objects.create_user(
        username="vecino1",
        email="vecino1@example.com",
        password="test-password-123!",
    )
    store = Store.objects.create(
        name="Panadería La Unión",
        slug="panaderia-la-union",
        store_type=StoreType.PANADERIA,
        address="Av. San Martín 200",
        barrio="San Martín",
        zona_amba=ZonaAmba.GBA_NORTE,
        location=Point(-58.538, -34.575, srid=4326),
    )
    discount = Discount.objects.create(
        chain=store.chain,
        payment_method=PaymentMethod.objects.get(id="mercado_pago"),
        percent_off=20,
        source=DiscountSource.VECINOS,
        submitted_by=user,
    )

    vote = DiscountVote.objects.create(discount=discount, user=user, vote=VoteValue.UP)
    assert vote.vote == 1

    with pytest.raises(IntegrityError), transaction.atomic():
        DiscountVote.objects.create(discount=discount, user=user, vote=VoteValue.DOWN)

    other = User.objects.create_user(
        username="vecino2",
        email="vecino2@example.com",
        password="test-password-123!",
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        DiscountVote.objects.create(discount=discount, user=other, vote=2)
