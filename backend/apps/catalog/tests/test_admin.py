import pytest
from django.contrib.gis.geos import Point
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User, UserRole
from apps.catalog.choices import DiscountSource, DiscountStatus, StoreType, ZonaAmba
from apps.catalog.models import Discount, PaymentMethod, Store


@pytest.mark.django_db
def test_admin_store_gis_widget_and_moderation_actions() -> None:
    admin_user = User.objects.create_superuser(
        username="admin",
        email="admin@santoahorro.ar",
        password="strong-test-password-123!",
        role=UserRole.ADMIN,
    )
    store = Store.objects.create(
        name="Chino Plaza",
        slug="chino-plaza",
        store_type=StoreType.CHINO,
        address="Mitre 400",
        barrio="San Martín",
        zona_amba=ZonaAmba.GBA_NORTE,
        location=Point(-58.538, -34.576, srid=4326),
    )
    pm = PaymentMethod.objects.get(id="efectivo")
    pending = Discount.objects.create(
        chain=store.chain,
        payment_method=pm,
        percent_off=15,
        source=DiscountSource.VECINOS,
        status=DiscountStatus.HIDDEN_PENDING_REVIEW,
    )
    active = Discount.objects.create(
        chain=store.chain,
        payment_method=pm,
        percent_off=10,
        source=DiscountSource.VECINOS,
        status=DiscountStatus.ACTIVE,
    )

    client = Client()
    client.force_login(admin_user)

    store_list_resp = client.get(reverse("admin:catalog_store_changelist"))
    assert store_list_resp.status_code == 200
    assert "Chino Plaza" in store_list_resp.content.decode()

    store_add_resp = client.get(reverse("admin:catalog_store_add"))
    assert store_add_resp.status_code == 200
    body = store_add_resp.content.decode()
    assert "OpenLayers" in body or "ol.css" in body or "MapWidget" in body
    assert "-58.42" in body and "-34.6" in body
    assert "tile.openstreetmap.org" in store_add_resp["Content-Security-Policy"]
    assert "cdn.jsdelivr.net" in store_add_resp["Content-Security-Policy"]

    mod_resp = client.get(f"{reverse('admin:catalog_discount_changelist')}?moderation=pending")
    assert mod_resp.status_code == 200
    mod_body = mod_resp.content.decode()
    assert "15%" in mod_body
    assert "10%" not in mod_body

    changelist_url = reverse("admin:catalog_discount_changelist")
    client.post(
        changelist_url,
        {"action": "approve_and_restore", "_selected_action": [str(pending.id)]},
        follow=True,
    )
    pending.refresh_from_db()
    assert pending.status == DiscountStatus.ACTIVE
    assert pending.last_validated_at is not None

    client.post(
        changelist_url,
        {"action": "mark_expired", "_selected_action": [str(active.id)]},
        follow=True,
    )
    active.refresh_from_db()
    assert active.status == DiscountStatus.EXPIRED

    client.post(
        changelist_url,
        {"action": "reject_discounts", "_selected_action": [str(pending.id)]},
        follow=True,
    )
    pending.refresh_from_db()
    assert pending.status == DiscountStatus.REJECTED
