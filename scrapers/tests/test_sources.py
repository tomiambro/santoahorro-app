import json
from datetime import UTC, date, datetime

import pytest

from santoahorro_scrapers.base.browser import BrowserUnavailableError
from santoahorro_scrapers.base.client import HttpClient
from santoahorro_scrapers.base.models import RawPayload, weekdays_to_mask
from santoahorro_scrapers.registry import get_scraper, list_scraper_keys
from santoahorro_scrapers.sources.coto import CotoPromosScraper
from santoahorro_scrapers.sources.cuenta_dni import CuentaDniScraper
from santoahorro_scrapers.sources.dia import DiaPromosScraper
from santoahorro_scrapers.sources.farmacity import FarmacityPromosScraper
from santoahorro_scrapers.sources.jumbo import JumboPromosScraper
from santoahorro_scrapers.sources.modo import ModoPromosScraper


def test_registry_lists_all_six_sources() -> None:
    keys = list_scraper_keys()
    assert keys == [
        "modo_promos",
        "cuenta_dni",
        "jumbo_promos",
        "dia_promos",
        "farmacity_promos",
        "coto_promos",
    ]
    assert get_scraper("coto_promos").uses_browser is True
    assert get_scraper("modo_promos").uses_browser is False


def test_modo_parser_extracts_banks_cap_channel_and_exclusions() -> None:
    scraper = ModoPromosScraper()
    raw = RawPayload(
        source_key="modo_promos",
        fetched_at=datetime(2026, 12, 28, tzinfo=UTC),
        payload=[
            {
                "slug": "jumbo-noviembre26",
                "benefit": {
                    "name": "20% en Jumbo",
                    "type": "cashback",
                    "status": "active",
                    "search_tags": "jumbo,martes,jueves,20%,reintegro,supermercado",
                    "debit_list": ["visa", "master"],
                    "credit_list": ["visa"],
                    "conditions": {
                        "schedule": {
                            "start_date": "2026-11-01",
                            "stop_date": "2027-01-31",
                            "days_of_week": ["tuesday", "thursday"],
                        },
                        "payment_flow": {"flows": ["instore", "online"]},
                    },
                    "card": {
                        "benefit": "20% de reintegro",
                        "validity_place": "Jumbo",
                        "cashback_cap": "25000",
                    },
                    "details": {
                        "faq": "<p><strong>Es acumulable con otras promociones ¡Sí!</strong></p>"
                    },
                    "terms_and_conditions": (
                        "<p>Tope de reintegro $25.000 por mes. No incluye carnes.</p>"
                    ),
                },
                "banks": [
                    {"name": "Banco Nación", "bcra_code": "0011", "hub_bank_id": "nacion"},
                    {"name": "Galicia", "bcra_code": "0007", "hub_bank_id": "galicia"},
                ],
            },
            {
                "slug": "transportevqrinterior-nov26",
                "benefit": {
                    "name": "50% en Transporte",
                    "type": "cashback",
                    "status": "active",
                    "search_tags": "transporte",
                    "card": {"benefit": "50%", "validity_place": "Transporte"},
                },
                "banks": [],
            },
        ],
    )
    deals = scraper.parse(raw)
    assert len(deals) == 2
    bna, galicia = deals
    assert bna.chain_id == "jumbo"
    assert bna.payment_method_id == "modo"
    assert bna.bank_issuer_id == "bna"
    assert bna.bank_bcra_code == "0011"
    assert bna.bank_modo_hub_id == "nacion"
    assert bna.percent_off == 20
    assert bna.cap_amount_ars == 25000
    assert bna.cap_period == "mensual"
    assert bna.channel == "both"
    assert bna.valid_days_mask == weekdays_to_mask(["tue", "thu"])
    assert bna.excluded_categories == ["carnes"]
    assert bna.is_stackable is True
    assert galicia.bank_issuer_id == "galicia"


def test_cuenta_dni_parser_handles_installments_and_filters_noise() -> None:
    scraper = CuentaDniScraper()
    future_ms = int(datetime(2027, 6, 30, 12, 0, tzinfo=UTC).timestamp() * 1000)
    past_ms = int(datetime(2025, 1, 1, 12, 0, tzinfo=UTC).timestamp() * 1000)
    raw = RawPayload(
        source_key="cuenta_dni",
        fetched_at=datetime(2026, 12, 28, tzinfo=UTC),
        payload=[
            {
                "id": 2001,
                "titulo": "Carnicerías, granjas y pescaderías",
                "subtitulo": "Todos los sábados",
                "porcentaje": 35,
                "bajada": "Tope de reintegro unificado: $6.000 por semana y por persona.",
                "legal": "Beneficio acumulable con otras promociones del mismo día.",
                "fecha_desde": f"/Date({past_ms})/",
                "fecha_hasta": f"/Date({future_ms})/",
                "oculto": 0,
            },
            {
                "id": 1096,
                "titulo": "Tarjeteá con Cuenta DNI",
                "subtitulo": "Todos los días, en comercios adheridos",
                "porcentaje": 3,
                "bajada": "3 cuotas sin interés con tarjeta de crédito.",
                "legal": "En comercios de barrio adheridos.",
                "fecha_desde": f"/Date({past_ms})/",
                "fecha_hasta": f"/Date({future_ms})/",
                "oculto": 0,
            },
            {
                "id": 9999,
                "titulo": "prueba Sincro carnicerias",
                "porcentaje": 50,
                "fecha_hasta": f"/Date({future_ms})/",
                "oculto": 0,
            },
            {
                "id": 8888,
                "titulo": "¡Tu mascota se merece lo mejor!",
                "porcentaje": 30,
                "fecha_hasta": f"/Date({future_ms})/",
                "oculto": 0,
            },
        ],
    )
    deals = scraper.parse(raw)
    assert len(deals) == 2
    carniceria, cuotas = deals
    assert carniceria.benefit_type == "cashback"
    assert carniceria.percent_off == 35
    assert carniceria.store_type_filter == ["carniceria"]
    assert carniceria.cap_amount_ars == 6000
    assert carniceria.cap_period == "semanal"
    assert carniceria.unified_cap_group == "cuenta_dni_semanal"
    assert carniceria.valid_days_mask == weekdays_to_mask(["sat"])
    assert carniceria.is_stackable is True

    assert cuotas.benefit_type == "installments"
    assert cuotas.installments_count == 3
    assert cuotas.percent_off is None


def test_jumbo_parser_filters_non_amba_and_electro_only() -> None:
    scraper = JumboPromosScraper()
    future_ts = str(int(datetime(2027, 6, 30, 12, 0, tzinfo=UTC).timestamp()))
    past_ts = str(int(datetime(2025, 1, 1, 12, 0, tzinfo=UTC).timestamp()))
    items = [
        {
            "banks": [{"name": "MODO"}],
            "checkout": True,
            "dateStart": past_ts,
            "dateEnd": future_ts,
            "days": ["5", "6"],
            "discount": "19.97",
            "discountText": "% ",
            "info": (
                "Viernes y sábados en locales y jumbo.com.ar. NO INCLUYE CARNES. No acumulable."
            ),
            "legals": "Tope de reintegro $25.000 por mes.",
        },
        {
            "banks": [{"name": "Club Rio Negro"}],
            "dateStart": past_ts,
            "dateEnd": future_ts,
            "days": ["1"],
            "discount": "15.00",
            "discountText": "",
            "info": "EN EL LOCAL JUMBO NEUQUEN. NO INCLUYE CARNES.",
        },
        {
            "banks": [{"name": "CencoPay"}],
            "dateStart": past_ts,
            "dateEnd": future_ts,
            "days": ["1", "2"],
            "discount": "18.00",
            "discountText": "cuotas sin interés",
            "info": "18 cuotas sin interés en electrodomésticos y línea blanca.",
        },
    ]
    raw = RawPayload(
        source_key="jumbo_promos",
        fetched_at=datetime(2026, 12, 28, tzinfo=UTC),
        payload={"value": json.dumps(items)},
    )
    deals = scraper.parse(raw)
    assert len(deals) == 1
    d = deals[0]
    assert d.percent_off == 20
    assert d.payment_method_id == "modo"
    assert d.channel == "both"
    assert d.excluded_categories == ["carnes"]
    assert d.is_stackable is False
    assert d.cap_amount_ars == 25000


def test_jumbo_parser_handles_fixed_ars_combo_and_full_conditions() -> None:
    scraper = JumboPromosScraper()
    future_ts = str(int(datetime(2027, 6, 30, 12, 0, tzinfo=UTC).timestamp()))
    past_ts = str(int(datetime(2025, 1, 1, 12, 0, tzinfo=UTC).timestamp()))
    long_info = (
        "VÁLIDO HACIENDO TU COMPRA CUALQUIER DÍA Y PROGRAMANDO LA ENTREGA LOS DÍAS JUEVES "
        "DEL MES, EN EL CASO DE COMPRAS ONLINE. VÁLIDO PARA COMPRAS POR UNA SUMA IGUAL O "
        "SUPERIOR A TOTAL DE $400.000 EN EL MES, ABONARLAS EN SU TOTALIDAD CON LA TARJETA Y "
        "RECIBIRÁN UN REINTEGRO POR $100.000 POR MES POR CUENTA. NO INCLUYE ELECTRO, CARNES, "
        "BODEGAS LA RURAL, RUTINI WINES, LEONCIO ARIZU, CHANDON, TERRAZAS DE LOS ANDES."
    )
    items = [
        {
            "banks": [{"name": "Amex"}],
            "dateStart": past_ts,
            "dateEnd": future_ts,
            "days": ["4"],
            "discount": "100.00",
            "discountText": "mil $",
            "installmentsText": "de reintegro en compras mensuales mayores a $400.000 en el mes",
            "info": long_info,
        },
        {
            "banks": [{"name": "CencoPay"}],
            "dateStart": past_ts,
            "dateEnd": future_ts,
            "days": ["2"],
            "discount": "25.00",
            "discountText": "% y 3 Cuotas Sin Interés",
            "installmentsText": "en toda la compra",
            "info": "Tope de reintegro $12.000 por compra.",
        },
        {
            "banks": [{"name": "Visa y Master"}],
            "dateStart": past_ts,
            "dateEnd": future_ts,
            "days": ["1"],
            "discount": "12.00",
            "discountText": "cuotas con interés",
            "installmentsText": "Todos los días",
            "info": "Financiación con interés.",
        },
        {
            "banks": [{"name": "Test"}],
            "dateStart": past_ts,
            "dateEnd": future_ts,
            "days": ["1"],
            "discount": "95.00",
            "discountText": "%",
            "info": "Valor erróneo mayor a 85%.",
        },
    ]
    raw = RawPayload(
        source_key="jumbo_promos",
        fetched_at=datetime(2026, 12, 31, tzinfo=UTC),
        payload={"value": json.dumps(items)},
    )
    deals = scraper.parse(raw)
    assert len(deals) == 2

    amex = deals[0]
    assert amex.benefit_type == "cashback"
    assert amex.percent_off == 25
    assert amex.min_purchase_ars == 400000
    assert amex.cap_amount_ars == 100000
    assert amex.cap_period == "mensual"
    assert len(amex.conditions) > 280
    assert "REINTEGRO POR $100.000 POR MES POR CUENTA" in amex.conditions

    combo = deals[1]
    assert combo.benefit_type == "cashback"
    assert combo.percent_off == 25
    assert combo.installments_count is None


def test_dia_parser_extracts_embedded_cms_cards() -> None:
    scraper = DiaPromosScraper()
    cards = [
        {
            "__editorItemTitle": "Galicia 25% de reintegro",
            "active": True,
            "daysToShow": {"monday": False, "tuesday": True, "wednesday": False},
            "availableOn": {"online": True, "store": True},
            "associatedBanks": [{"__editorItemTitle": "Banco Galicia"}],
            "terms": (
                "VIGENCIA DESDE EL 01/12/2026 HASTA EL 31/12/2027. "
                "25% DE AHORRO CON MODO. TOPE DE REINTEGRO $15.000 POR MES."
            ),
        },
        {
            "__editorItemTitle": "Expired promo",
            "active": True,
            "daysToShow": {"monday": True},
            "availableOn": {"store": True},
            "associatedBanks": [{"__editorItemTitle": "Banco Macro"}],
            "terms": "HASTA EL 30/09/2025. 20% DE AHORRO.",
        },
    ]
    html = f"<script>window.__RUNTIME__ = {{'cards': {json.dumps(cards)}}};</script>".replace(
        "'cards'", '"cards"'
    )
    deals = scraper.parse(
        RawPayload(
            source_key="dia_promos", fetched_at=datetime(2026, 12, 28, tzinfo=UTC), payload=html
        )
    )
    assert len(deals) == 1
    d = deals[0]
    assert d.chain_id == "dia"
    assert d.bank_issuer_id == "galicia"
    assert d.payment_method_id == "modo"
    assert d.percent_off == 25
    assert d.cap_amount_ars == 15000
    assert d.cap_period == "mensual"
    assert d.channel == "both"
    assert d.valid_until == date(2027, 12, 31)
    assert d.valid_days_mask == weekdays_to_mask(["tue"])


def test_farmacity_parser_extracts_sections_and_skips_noa() -> None:
    scraper = FarmacityPromosScraper()
    html = """
    <html><body>
      <h2>Banco Galicia</h2>
      <p>
        Jueves 25% de Ahorro, Exclusivo abonando a través de MODO con tarjetas de Débito Visa.
        Tope de reintegro $ 15.000 por cuenta, por mes. SUCURSALES
      </p>
      <h2>Tarjeta Naranja</h2>
      <p>
        Especial NOA - NEA y CBA - Todos los dias Solo 6 Cuotas sin interes con tarjetas de
        Crédito. SUCURSALES
      </p>
      <h2>MERCADO PAGO</h2>
      <p>
        Miércoles 20% de descuento. Válido para pagos con Tarjeta de Crédito Mercado Pago.
        Compra mínima $50.000. Tope de reintegro $12.000 por mes. TIENDA ON LINE y SUCURSALES
      </p>
    </body></html>
    """
    deals = scraper.parse(
        RawPayload(
            source_key="farmacity_promos",
            fetched_at=datetime(2026, 12, 28, tzinfo=UTC),
            payload=html,
        )
    )
    assert len(deals) == 2
    galicia, mp = deals
    assert galicia.bank_issuer_id == "galicia"
    assert galicia.payment_method_id == "modo"
    assert galicia.percent_off == 25
    assert galicia.channel == "instore"
    assert galicia.cap_amount_ars == 15000
    assert mp.payment_method_id == "credito"
    assert mp.bank_issuer_id == "mercado_pago"
    assert mp.min_purchase_ars == 50000
    assert mp.channel == "both"
    assert mp.valid_days_mask == weekdays_to_mask(["wed"])


def test_coto_parser_and_browser_disabled_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    scraper = CotoPromosScraper()
    html = """
    <html><body>
      <article class="promo-card">
        <img src="/img/logo_icbc_1.png" alt="ICBC" />
        <p>
          30% DE DESCUENTO PLAN SUELDO Lunes y Jueves con crédito Visa.
          Tope de reintegro de $20.000 por transacción. Sucursales y Online.
        </p>
      </article>
    </body></html>
    """
    deals = scraper.parse(
        RawPayload(
            source_key="coto_promos",
            fetched_at=datetime(2026, 12, 28, tzinfo=UTC),
            payload=html,
        )
    )
    assert len(deals) == 1
    assert deals[0].chain_id == "coto"
    assert deals[0].bank_issuer_id == "icbc"
    assert deals[0].percent_off == 30
    assert deals[0].cap_amount_ars == 20000
    assert deals[0].cap_period == "por_compra"
    assert deals[0].eligibility_note == "Plan Sueldo"

    monkeypatch.delenv("USE_BROWSER", raising=False)
    with pytest.raises(BrowserUnavailableError):
        scraper.fetch(HttpClient(resolve_dns=False))


def test_modo_skips_unrecognized_merchants_regional_promos_and_unknown_banks() -> None:
    scraper = ModoPromosScraper()
    raw = RawPayload(
        source_key="modo_promos",
        fetched_at=datetime(2026, 12, 28, tzinfo=UTC),
        payload=[
            {
                "slug": "farmacia-vilela-oct26",
                "benefit": {
                    "name": "20% en Farmacia Vilela",
                    "type": "cashback",
                    "status": "active",
                    "search_tags": "farmacias,20%",
                    "card": {"benefit": "20% de reintegro", "validity_place": "Farmacia Vilela"},
                },
                "banks": [{"name": "Galicia", "bcra_code": "0007", "hub_bank_id": "galicia"}],
            },
            {
                "slug": "30-regional-supermercados-ene26",
                "benefit": {
                    "name": "30% en supermercados",
                    "type": "cashback",
                    "status": "active",
                    "search_tags": "supermercados,30%",
                    "card": {
                        "benefit": "30% de reintegro",
                        "validity_place": "Supermercados",
                        "participating_bank": "Corrientes",
                    },
                },
                "banks": [{"name": "Banco de Corrientes", "bcra_code": "0094"}],
            },
            {
                "slug": "coto-test-banks",
                "benefit": {
                    "name": "25% en COTO",
                    "type": "cashback",
                    "status": "active",
                    "card": {"benefit": "25% de reintegro", "validity_place": "COTO"},
                },
                "banks": [
                    {"name": "Banco del Chubut", "bcra_code": "0083"},
                    {"name": "Banco Galicia", "bcra_code": "0007", "hub_bank_id": "galicia"},
                ],
            },
        ],
    )
    deals = scraper.parse(raw)
    assert len(deals) == 1
    assert deals[0].chain_id == "coto"
    assert deals[0].bank_issuer_id == "galicia"


def test_farmacity_parser_extracts_embedded_vtex_json() -> None:
    scraper = FarmacityPromosScraper()
    rows = [
        {
            "Logo": "payment-galicia.png",
            "Tarjeta": "VISA",
            "Banco": "GALICIA",
            "Nombre": "Banco Galicia",
            "Cuotas": "1",
            "Tienda": "SUCURSAL",
            "Promoción": (
                "Jueves 25% de Ahorro, Exclusivo abonando a través de MODO con tarjetas de "
                "Débito Visa. Tope de reintegro $ 15.000 por cuenta, por mes. SUCURSALES"
            ),
            "Legales": "<span>No acumulable.</span>",
        },
        {
            "Logo": "",
            "Tarjeta": "VISA",
            "Banco": "GALICIA",
            "Nombre": "Banco Galicia",
            "Cuotas": "2",
            "Tienda": "",
            "Promoción": "",
            "Legales": "",
        },
    ]
    embedded = json.dumps(json.dumps(rows, indent=2, ensure_ascii=False))
    html = f'<script>window.__STATE__ = {{"data": {embedded}}};</script>'
    deals = scraper.parse(
        RawPayload(
            source_key="farmacity_promos",
            fetched_at=datetime(2026, 12, 28, tzinfo=UTC),
            payload=html,
        )
    )
    assert len(deals) == 1
    d = deals[0]
    assert d.chain_id == "farmacity"
    assert d.bank_issuer_id == "galicia"
    assert d.payment_method_id == "modo"
    assert d.percent_off == 25
    assert d.cap_amount_ars == 15000
    assert d.cap_period == "mensual"
    assert d.is_stackable is False
