from datetime import UTC, date, datetime

import pytest
from django.contrib.gis.geos import Point
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction

from apps.catalog.choices import (
    BenefitType,
    CapPeriod,
    CategorySlug,
    DiscountSource,
    DiscountStatus,
    PromoChannel,
    StoreType,
    WeekdayBit,
    ZonaAmba,
    build_valid_days_mask,
    format_valid_days_mask,
)
from apps.catalog.models import (
    ARGENTINA_TZ,
    BankIssuer,
    Chain,
    Discount,
    PaymentMethod,
    Store,
)


@pytest.mark.django_db
def test_reference_data_seeded_accurately() -> None:
    assert PaymentMethod.objects.count() == 8
    assert BankIssuer.objects.count() == 16
    assert Chain.objects.count() == 9

    hex_map = dict(PaymentMethod.objects.values_list("id", "accent_hex"))
    assert hex_map == {
        "efectivo": "#F59E0B",
        "transferencia": "#6366F1",
        "modo": "#00B87C",
        "mercado_pago": "#009EE3",
        "cuenta_dni": "#16A34A",
        "debito": "#3B82F6",
        "credito": "#E11D48",
        "nfc": "#F97316",
    }

    assert Chain.objects.get(id="farmacity").is_full_basket_chain is False
    assert Chain.objects.get(id="coto").is_full_basket_chain is True
    assert BankIssuer.objects.get(id="bna").bcra_code == "0011"
    assert BankIssuer.objects.get(id="galicia").bcra_code == "0007"
    assert BankIssuer.objects.get(id="macro").bcra_code == "0285"


@pytest.mark.django_db
def test_store_defaults_and_directions_url() -> None:
    coto = Chain.objects.get(id="coto")
    supermarket = Store.objects.create(
        name="Coto Palermo",
        slug="coto-palermo",
        chain=coto,
        store_type=StoreType.SUPERMERCADO,
        address="Av. Santa Fe 3253",
        barrio="Palermo",
        zona_amba=ZonaAmba.CABA,
        location=Point(-58.4106, -34.5889, srid=4326),
    )
    assert supermarket.is_full_basket is True
    assert CategorySlug.CARNES in supermarket.default_categories
    assert supermarket.directions_url == (
        "https://www.google.com/maps/search/?api=1&query=-34.588900,-58.410600"
    )

    # Explicit override sticks on update
    supermarket.is_full_basket = False
    supermarket.save()
    supermarket.refresh_from_db()
    assert supermarket.is_full_basket is False

    farmacia = Store.objects.create(
        name="Farmacity Cabildo",
        slug="farmacity-cabildo",
        chain=Chain.objects.get(id="farmacity"),
        store_type=StoreType.FARMACIA,
        address="Av. Cabildo 2040",
        barrio="Belgrano",
        zona_amba=ZonaAmba.CABA,
        location=Point(-58.4565, -34.5612, srid=4326),
        google_maps_url="https://maps.app.goo.gl/example",
    )
    assert farmacia.is_full_basket is False
    assert farmacia.default_categories == [CategorySlug.FARMACIA]
    assert farmacia.directions_url == "https://maps.app.goo.gl/example"


@pytest.mark.django_db
def test_store_external_ref_partial_unique_constraint() -> None:
    point = Point(-58.5382, -34.5754, srid=4326)
    Store.objects.create(
        name="Dia San Martin 1",
        slug="dia-san-martin-1",
        store_type=StoreType.SUPERMERCADO,
        address="Calle 1",
        barrio="San Martín",
        zona_amba=ZonaAmba.GBA_NORTE,
        location=point,
        external_source="",
        external_id="",
    )
    # Blank external refs are exempt from uniqueness
    Store.objects.create(
        name="Dia San Martin 2",
        slug="dia-san-martin-2",
        store_type=StoreType.SUPERMERCADO,
        address="Calle 2",
        barrio="San Martín",
        zona_amba=ZonaAmba.GBA_NORTE,
        location=point,
        external_source="",
        external_id="",
    )
    Store.objects.create(
        name="Carrefour Express 1",
        slug="carrefour-express-1",
        store_type=StoreType.SUPERMERCADO,
        address="Calle 3",
        barrio="San Martín",
        zona_amba=ZonaAmba.GBA_NORTE,
        location=point,
        external_source="vtex_carrefour",
        external_id="101",
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        Store.objects.create(
            name="Carrefour Express Dup",
            slug="carrefour-express-dup",
            store_type=StoreType.SUPERMERCADO,
            address="Calle 4",
            barrio="San Martín",
            zona_amba=ZonaAmba.GBA_NORTE,
            location=point,
            external_source="vtex_carrefour",
            external_id="101",
        )


@pytest.mark.django_db
def test_discount_phase1_source_constraint_model_and_raw_sql() -> None:
    store = Store.objects.create(
        name="Verdulería Don Pepe",
        slug="verduleria-don-pepe",
        store_type=StoreType.VERDULERIA,
        address="Av. Balbín 1200",
        barrio="San Martín",
        zona_amba=ZonaAmba.GBA_NORTE,
        location=Point(-58.538, -34.576, srid=4326),
    )
    pm = PaymentMethod.objects.get(id="cuenta_dni")

    invalid_discount = Discount(
        store=store,
        payment_method=pm,
        percent_off=20,
        source="comercio",
    )
    with pytest.raises(ValidationError):
        invalid_discount.full_clean()

    with pytest.raises(IntegrityError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO catalog_discount (
                id, created_at, updated_at, store_id, payment_method_id,
                benefit_type, percent_off, channel, valid_days_mask,
                excluded_categories, unified_cap_group, card_scope,
                eligibility_note, conditions, source, status,
                upvotes_count, downvotes_count
            ) VALUES (
                gen_random_uuid(), now(), now(), %s, %s,
                %s, 20, %s, 127,
                ARRAY[]::varchar[], '', '',
                '', '', 'comercio', %s,
                0, 0
            )
            """,
            [
                str(store.id),
                pm.id,
                BenefitType.CASHBACK,
                PromoChannel.INSTORE,
                DiscountStatus.ACTIVE,
            ],
        )


@pytest.mark.django_db
def test_discount_benefit_and_date_constraints() -> None:
    store = Store.objects.create(
        name="Jumbo Palermo",
        slug="jumbo-palermo",
        chain=Chain.objects.get(id="jumbo"),
        store_type=StoreType.SUPERMERCADO,
        address="Av. Bullrich 345",
        barrio="Palermo",
        zona_amba=ZonaAmba.CABA,
        location=Point(-58.4267, -34.5754, srid=4326),
    )
    pm = PaymentMethod.objects.get(id="modo")
    bank = BankIssuer.objects.get(id="galicia")

    # Installments promo without percent_off is valid (e.g., Cuenta DNI 3 cuotas)
    installment_promo = Discount.objects.create(
        store=store,
        payment_method=pm,
        bank_issuer=bank,
        benefit_type=BenefitType.INSTALLMENTS,
        installments_count=3,
        percent_off=None,
        cap_period=CapPeriod.SIN_TOPE,
        source=DiscountSource.OFICIAL,
    )
    installment_promo.full_clean()

    # Installments promo missing installments_count fails
    bad_installment = Discount(
        store=store,
        payment_method=pm,
        benefit_type=BenefitType.INSTALLMENTS,
        installments_count=None,
        source=DiscountSource.OFICIAL,
    )
    with pytest.raises(ValidationError):
        bad_installment.full_clean()
    with pytest.raises(IntegrityError), transaction.atomic():
        bad_installment.save()

    # Cashback missing percent_off fails
    bad_cashback = Discount(
        store=store,
        payment_method=pm,
        benefit_type=BenefitType.CASHBACK,
        percent_off=None,
        source=DiscountSource.OFICIAL,
    )
    with pytest.raises(ValidationError):
        bad_cashback.full_clean()
    with pytest.raises(IntegrityError), transaction.atomic():
        bad_cashback.save()

    # valid_until before valid_from fails
    bad_dates = Discount(
        store=store,
        payment_method=pm,
        benefit_type=BenefitType.INSTANT_DISCOUNT,
        percent_off=25,
        valid_from=date(2026, 12, 31),
        valid_until=date(2026, 12, 1),
        source=DiscountSource.OFICIAL,
    )
    with pytest.raises(ValidationError):
        bad_dates.full_clean()
    with pytest.raises(IntegrityError), transaction.atomic():
        bad_dates.save()


@pytest.mark.django_db
def test_discount_partial_unique_external_ref() -> None:
    store = Store.objects.create(
        name="Disco Belgrano",
        slug="disco-belgrano",
        chain=Chain.objects.get(id="disco"),
        store_type=StoreType.SUPERMERCADO,
        address="Av. Cabildo 1500",
        barrio="Belgrano",
        zona_amba=ZonaAmba.CABA,
        location=Point(-58.449, -34.567, srid=4326),
    )
    pm = PaymentMethod.objects.get(id="modo")
    Discount.objects.create(
        store=store,
        payment_method=pm,
        percent_off=20,
        source=DiscountSource.VECINOS,
        external_ref=None,
    )
    Discount.objects.create(
        store=store,
        payment_method=pm,
        percent_off=15,
        source=DiscountSource.VECINOS,
        external_ref=None,
    )
    Discount.objects.create(
        store=store,
        payment_method=pm,
        percent_off=25,
        source=DiscountSource.OFICIAL,
        external_ref="modo:disco-25",
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        Discount.objects.create(
            store=store,
            payment_method=pm,
            percent_off=30,
            source=DiscountSource.OFICIAL,
            external_ref="modo:disco-25",
        )


@pytest.mark.django_db
def test_discount_categories_and_argentina_timezone_validity() -> None:
    store = Store.objects.create(
        name="Vea Vicente López",
        slug="vea-vicente-lopez",
        chain=Chain.objects.get(id="vea"),
        store_type=StoreType.SUPERMERCADO,
        address="Av. Maipú 1500",
        barrio="Vicente López",
        zona_amba=ZonaAmba.GBA_NORTE,
        location=Point(-58.477, -34.525, srid=4326),
    )
    pm = PaymentMethod.objects.get(id="debito")
    discount = Discount.objects.create(
        store=store,
        payment_method=pm,
        percent_off=25,
        valid_days_mask=build_valid_days_mask([0]),  # Mondays only
        valid_from=date(2026, 12, 1),
        valid_until=date(2026, 12, 31),
        excluded_categories=[CategorySlug.CARNES],
        source=DiscountSource.OFICIAL,
    )

    assert discount.applies_to_category(CategorySlug.ALMACEN) is True
    assert discount.applies_to_category(CategorySlug.CARNES) is False
    assert discount.applies_to_category(CategorySlug.FARMACIA) is False
    assert format_valid_days_mask(WeekdayBit.ALL_DAYS) == "Todos los días"
    assert format_valid_days_mask(discount.valid_days_mask) == "Lun"

    # 2026-12-29T01:00:00Z is Monday 2026-12-28 22:00 ART (not Tuesday)
    utc_instant = datetime(2026, 12, 29, 1, 0, 0, tzinfo=UTC)
    art_date = utc_instant.astimezone(ARGENTINA_TZ).date()
    assert art_date == date(2026, 12, 28)
    assert art_date.weekday() == 0
    assert discount.is_valid_on(art_date) is True
    assert discount.is_valid_on(date(2026, 12, 29)) is False
    assert discount.is_valid_on(date(2026, 11, 30)) is False
    assert discount.is_valid_on(date(2027, 1, 4)) is False

    discount.status = DiscountStatus.HIDDEN_PENDING_REVIEW
    assert discount.is_valid_on(art_date) is False
