from santoahorro_scrapers.base.models import ALL_DAYS_MASK, weekdays_to_mask
from santoahorro_scrapers.base.parsing import (
    classify_amba_location,
    is_non_amba_only_promo,
    normalize_bank_key,
    normalize_chain_id,
    parse_cap_ars,
    parse_card_scope,
    parse_eligibility_note,
    parse_excluded_categories,
    parse_is_stackable,
    parse_spanish_weekdays,
)


def test_parse_spanish_weekdays() -> None:
    assert parse_spanish_weekdays("Todos los días") == ALL_DAYS_MASK
    assert parse_spanish_weekdays("Lunes a Jueves") == weekdays_to_mask(
        ["mon", "tue", "wed", "thu"]
    )
    assert parse_spanish_weekdays("Ma a Vi") == weekdays_to_mask(["tue", "wed", "thu", "fri"])
    assert parse_spanish_weekdays("Martes y Miércoles") == weekdays_to_mask(["tue", "wed"])
    assert parse_spanish_weekdays("Ahorrá todos los sábados") == weekdays_to_mask(["sat"])
    assert parse_spanish_weekdays("Viernes a domingo") == weekdays_to_mask(["fri", "sat", "sun"])
    assert parse_spanish_weekdays("sin dias") is None


def test_parse_cap_ars() -> None:
    assert parse_cap_ars("¡SIN TOPE!") == (None, "sin_tope")
    assert parse_cap_ars("Tope de reintegro de $20.000 por transacción.") == (20000, "por_compra")
    assert parse_cap_ars("Tope de reintegro: $ 15.000 por cuenta, por mes.") == (15000, "mensual")
    assert parse_cap_ars("Tope de reintegro unificado: $6.000 por semana y por persona.") == (
        6000,
        "semanal",
    )
    assert parse_cap_ars("Tope de reintegro $ 10,000 por mes.") == (10000, "mensual")
    assert parse_cap_ars("Tope de $4.000 por día") == (4000, "diario")


def test_parse_excluded_categories_stackable_scope_and_eligibility() -> None:
    text = (
        "NO INCLUYE ELECTRODOMÉSTICOS, CARNES, FRUTAS Y VERDURAS, BODEGAS. "
        "NO ACUMULABLE CON OTRAS PROMOCIONES."
    )
    assert parse_excluded_categories(text) == ["carnes", "frutas_verduras"]
    assert parse_is_stackable(text) is False
    assert parse_is_stackable("Beneficio acumulable con otras promociones del mismo día.") is True
    assert parse_card_scope("Tarjetas de Crédito y Débito Visa y Mastercard") == (
        "Crédito / Débito · Visa, Mastercard"
    )
    assert parse_eligibility_note("Especial Jubilados · PLAN SUELDO") == "Plan Sueldo, Jubilados"


def test_is_non_amba_only_promo() -> None:
    assert is_non_amba_only_promo("Especial NOA - NEA y CBA") is True
    assert is_non_amba_only_promo("EN EL LOCAL JUMBO NEUQUEN, JUAN JULIÁN LASTRA 2400") is True
    assert is_non_amba_only_promo("EN LA REPÚBLICA ARGENTINA") is False
    assert is_non_amba_only_promo("Válido en CABA y GBA") is False
    assert is_non_amba_only_promo("En locales de Córdoba y Buenos Aires") is False


def test_normalize_bank_and_chain_keys() -> None:
    assert normalize_bank_key(bcra_code="0011") == "bna"
    assert normalize_bank_key(bcra_code="00007") == "galicia"
    assert normalize_bank_key(modo_hub_id="nacion") == "bna"
    assert normalize_bank_key("Banco de la Nación Argentina") == "bna"
    assert normalize_bank_key("Tarjeta Naranja X") == "naranja_x"
    assert normalize_bank_key("BruPlus") == "brubank"
    assert normalize_chain_id("Carrefour Express Medrano") == ("carrefour", "Express")
    assert normalize_chain_id("ChangoMás") == ("changomas", "")
    assert normalize_chain_id("superdia-noviembre26") == ("dia", "")
    assert normalize_chain_id("Farmacity Cabildo") == ("farmacity", "")


def test_classify_amba_location() -> None:
    assert classify_amba_location(
        -34.5889, -58.4106, city="Ciudad Autónoma de Buenos Aires", suburb="Palermo"
    ) == ("Palermo", "caba")
    assert classify_amba_location(-34.5754, -58.5382, city="General San Martín") == (
        "General San Martín",
        "gba_norte",
    )
    assert classify_amba_location(-34.6500, -58.6200, city="Morón") == ("Morón", "gba_oeste")
    assert classify_amba_location(-34.6611, -58.3647, city="Avellaneda") == (
        "Avellaneda",
        "gba_sur",
    )
    # Outside AMBA (Córdoba)
    assert classify_amba_location(-31.4201, -64.1888, city="Córdoba") is None
