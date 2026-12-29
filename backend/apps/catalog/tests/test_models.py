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
    assert BankIssuer.objects.count() == 17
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

    assert PaymentMethod.objects.get(id="mercado_pago").display_name == "MP (dinero en cuenta)"
    assert BankIssuer.objects.get(id="mercado_pago").display_name == "Mercado Pago"

    farmacity_chain = Chain.objects.get(id="farmacity")
    assert farmacity_chain.is_full_basket_chain is False
    assert farmacity_chain.store_type == StoreType.FARMACIA
    assert farmacity_chain.default_categories == [CategorySlug.FARMACIA]

    coto_chain = Chain.objects.get(id="coto")
    assert coto_chain.is_full_basket_chain is True
    assert coto_chain.store_type == StoreType.SUPERMERCADO
    assert CategorySlug.CARNES in coto_chain.default_categories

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

    # Standalone store auto-creates a 1:1 Chain wrapper
    verduleria = Store.objects.create(
        name="Verdulería El Sol",
        slug="verduleria-el-sol",
        store_type=StoreType.VERDULERIA,
        address="Av. Mitre 500",
        barrio="San Martín",
        zona_amba=ZonaAmba.GBA_NORTE,
        location=Point(-58.538, -34.576, srid=4326),
    )
    assert verduleria.chain_id == "verduleria-el-sol"
    assert verduleria.chain.is_single_store is True
    assert verduleria.chain.is_full_basket_chain is False
    assert verduleria.chain.store_type == StoreType.VERDULERIA
    assert verduleria.chain.default_categories == [CategorySlug.FRUTAS_VERDURAS]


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
        chain=store.chain,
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
                id, created_at, updated_at, chain_id, payment_method_id,
                benefit_type, percent_off, channel, valid_days_mask,
                excluded_categories, unified_cap_group, card_scope,
                eligibility_note, conditions, source, source_key,
                missed_runs_count, status, upvotes_count, downvotes_count
            ) VALUES (
                gen_random_uuid(), now(), now(), %s, %s,
                %s, 20, %s, 127,
                ARRAY[]::varchar[], '', '',
                '', '', 'comercio', '',
                0, %s, 0, 0
            )
            """,
            [
                store.chain_id,
                pm.id,
                BenefitType.CASHBACK,
                PromoChannel.INSTORE,
                DiscountStatus.ACTIVE,
            ],
        )


@pytest.mark.django_db
def test_discount_benefit_and_date_constraints() -> None:
    jumbo = Chain.objects.get(id="jumbo")
    pm = PaymentMethod.objects.get(id="modo")
    bank = BankIssuer.objects.get(id="galicia")

    # Installments promo without percent_off and with min_purchase_ars is valid
    installment_promo = Discount.objects.create(
        chain=jumbo,
        payment_method=pm,
        bank_issuer=bank,
        benefit_type=BenefitType.INSTALLMENTS,
        installments_count=3,
        percent_off=None,
        cap_period=CapPeriod.SIN_TOPE,
        min_purchase_ars=120000,
        source=DiscountSource.OFICIAL,
    )
    installment_promo.full_clean()

    # min_purchase_ars = 0 fails DB CHECK constraint
    bad_min_purchase = Discount(
        chain=jumbo,
        payment_method=pm,
        benefit_type=BenefitType.INSTALLMENTS,
        installments_count=3,
        min_purchase_ars=0,
        source=DiscountSource.OFICIAL,
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        bad_min_purchase.save()

    # Installments promo missing installments_count fails
    bad_installment = Discount(
        chain=jumbo,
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
        chain=jumbo,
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
        chain=jumbo,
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
    disco = Chain.objects.get(id="disco")
    pm = PaymentMethod.objects.get(id="modo")
    Discount.objects.create(
        chain=disco,
        payment_method=pm,
        percent_off=20,
        source=DiscountSource.VECINOS,
        external_ref=None,
    )
    Discount.objects.create(
        chain=disco,
        payment_method=pm,
        percent_off=15,
        source=DiscountSource.VECINOS,
        external_ref=None,
    )
    Discount.objects.create(
        chain=disco,
        payment_method=pm,
        percent_off=25,
        source=DiscountSource.OFICIAL,
        external_ref="modo:disco-25",
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        Discount.objects.create(
            chain=disco,
            payment_method=pm,
            percent_off=30,
            source=DiscountSource.OFICIAL,
            external_ref="modo:disco-25",
        )


@pytest.mark.django_db
def test_discount_categories_and_argentina_timezone_validity() -> None:
    vea = Chain.objects.get(id="vea")
    pm = PaymentMethod.objects.get(id="debito")
    discount = Discount.objects.create(
        chain=vea,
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
