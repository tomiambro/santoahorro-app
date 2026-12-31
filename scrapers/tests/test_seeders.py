from datetime import UTC, datetime

from santoahorro_scrapers.base.models import RawPayload
from santoahorro_scrapers.seeders.osm_overpass import OsmOverpassSeeder
from santoahorro_scrapers.seeders.vtex_pickup import VtexPickupSeeder


def test_vtex_pickup_seeder_parses_and_filters_amba() -> None:
    seeder = VtexPickupSeeder(
        chain_id="carrefour",
        base_url="https://www.carrefour.com.ar",
        external_source="vtex_carrefour",
        store_type="supermercado",
    )
    raw = RawPayload(
        source_key="vtex_carrefour",
        fetched_at=datetime(2026, 12, 28, tzinfo=UTC),
        payload=[
            {
                "pickupPoint": {
                    "friendlyName": "Avenida Medrano 686 Express",
                    "address": {
                        "addressId": "0404PR",
                        "street": "Avenida Medrano",
                        "number": "686",
                        "neighborhood": "Almagro",
                        "city": "Ciudad Autónoma de Buenos Aires",
                        "state": "Ciudad Autónoma de Buenos Aires",
                        "geoCoordinates": [-58.4207, -34.6025],
                    },
                }
            },
            # Duplicate from overlapping tile
            {
                "pickupPoint": {
                    "friendlyName": "Avenida Medrano 686 Express",
                    "address": {
                        "addressId": "0404PR",
                        "street": "Avenida Medrano",
                        "number": "686",
                        "geoCoordinates": [-58.4207, -34.6025],
                    },
                }
            },
            # Outside AMBA (Mendoza)
            {
                "pickupPoint": {
                    "friendlyName": "Carrefour Mendoza",
                    "address": {
                        "addressId": "MZA01",
                        "street": "San Martín",
                        "number": "100",
                        "city": "Mendoza",
                        "geoCoordinates": [-68.8458, -32.8895],
                    },
                }
            },
        ],
    )
    stores = seeder.parse(raw)
    assert len(stores) == 1
    s = stores[0]
    assert s.external_source == "vtex_carrefour"
    assert s.external_id == "0404PR"
    assert s.chain_id == "carrefour"
    assert s.store_format == "Express"
    assert s.is_full_basket is True
    assert s.zona_amba == "caba"
    assert s.address == "Avenida Medrano 686"


def test_vtex_pickup_seeder_filters_third_party_and_cleans_dia_names() -> None:
    farma_seeder = VtexPickupSeeder(
        chain_id="farmacity",
        base_url="https://www.farmacity.com",
        external_source="vtex_farmacity",
        store_type="farmacia",
        display_name="Farmacity",
        allowed_id_prefixes=("farmacityarsuc",),
    )
    farma_raw = RawPayload(
        source_key="vtex_farmacity",
        fetched_at=datetime(2026, 12, 31, tzinfo=UTC),
        payload=[
            {
                "pickupPoint": {
                    "id": "farmacityarsuc329_20329",
                    "friendlyName": "Farmacity Santa Fe y Coronel Diaz",
                    "address": {
                        "addressId": "20329",
                        "street": "Avenida Santa Fe",
                        "number": "3200",
                        "neighborhood": "Palermo",
                        "city": "Ciudad Autónoma de Buenos Aires",
                        "geoCoordinates": [-58.4106, -34.5889],
                    },
                }
            },
            {
                "pickupPoint": {
                    "id": "1_8418",
                    "friendlyName": "PICKIT - Agencia de Lotería - La Kabala [Ayacucho 2478]",
                    "address": {
                        "addressId": "8418",
                        "street": "Ayacucho",
                        "number": "2478",
                        "city": "General San Martín",
                        "geoCoordinates": [-58.5382, -34.5754],
                    },
                }
            },
            {
                "pickupPoint": {
                    "id": "1_20294",
                    "friendlyName": "Simplicity Alvear e Independencia",
                    "address": {
                        "addressId": "20294",
                        "street": "Alvear",
                        "number": "100",
                        "city": "Martínez",
                        "geoCoordinates": [-58.4981, -34.4890],
                    },
                }
            },
        ],
    )
    farma_stores = farma_seeder.parse(farma_raw)
    assert [s.external_id for s in farma_stores] == ["20329"]
    assert farma_stores[0].name == "Farmacity Santa Fe y Coronel Diaz"

    dia_seeder = VtexPickupSeeder(
        chain_id="dia",
        base_url="https://diaonline.supermercadosdia.com.ar",
        external_source="vtex_dia",
        store_type="supermercado",
        display_name="Día",
    )
    dia_raw = RawPayload(
        source_key="vtex_dia",
        fetched_at=datetime(2026, 12, 31, tzinfo=UTC),
        payload=[
            {
                "pickupPoint": {
                    "id": "ardiaprod523_pup523P",
                    "friendlyName": "Retiro en Tienda Palermo P",
                    "address": {
                        "addressId": "pup523P",
                        "street": "Raúl Scalabrini Ortiz",
                        "number": "2100",
                        "neighborhood": "Palermo",
                        "city": "Ciudad Autónoma de Buenos Aires",
                        "geoCoordinates": [-58.4150, -34.5880],
                    },
                }
            },
            {
                "pickupPoint": {
                    "id": "ardiaprod999_andreani",
                    "friendlyName": "Andreani Punto de Retiro",
                    "address": {
                        "addressId": "andreani99",
                        "street": "Córdoba",
                        "number": "5000",
                        "city": "Ciudad Autónoma de Buenos Aires",
                        "geoCoordinates": [-58.4300, -34.5890],
                    },
                }
            },
        ],
    )
    dia_stores = dia_seeder.parse(dia_raw)
    assert len(dia_stores) == 1
    assert dia_stores[0].name == "Día Palermo"


def test_osm_overpass_seeder_parses_nodes_and_ways() -> None:
    seeder = OsmOverpassSeeder()
    raw = RawPayload(
        source_key="osm_overpass",
        fetched_at=datetime(2026, 12, 28, tzinfo=UTC),
        payload={
            "elements": [
                {
                    "type": "node",
                    "id": 1001,
                    "lat": -34.5754,
                    "lon": -58.5382,
                    "tags": {
                        "name": "Coto",
                        "shop": "supermarket",
                        "addr:street": "Belgrano",
                        "addr:housenumber": "3500",
                        "addr:city": "San Martín",
                    },
                },
                {
                    "type": "way",
                    "id": 2002,
                    "center": {"lat": -34.5612, "lon": -58.4565},
                    "tags": {
                        "name": "Farmacity",
                        "brand": "Farmacity",
                        "amenity": "pharmacy",
                        "addr:suburb": "Belgrano",
                        "addr:state": "CABA",
                    },
                },
                {
                    "type": "node",
                    "id": 3003,
                    "lat": -34.58,
                    "lon": -58.42,
                    "tags": {"name": "Almacén Pepe", "shop": "convenience"},
                },
                {
                    "type": "node",
                    "id": 4004,
                    "lat": -34.59,
                    "lon": -58.41,
                    "tags": {"name": "Supermercado Buen Día", "shop": "supermarket"},
                },
                {
                    "type": "node",
                    "id": 5005,
                    "lat": -34.595,
                    "lon": -58.415,
                    "tags": {
                        "name": "Supermercado",
                        "brand:wikidata": "Q925132",
                        "shop": "supermarket",
                    },
                },
            ]
        },
    )
    stores = seeder.parse(raw)
    assert len(stores) == 3
    coto, farma, dia = stores
    assert coto.external_id == "node/1001"
    assert coto.chain_id == "coto"
    assert coto.zona_amba == "gba_norte"
    assert coto.is_full_basket is True
    assert farma.external_id == "way/2002"
    assert farma.chain_id == "farmacity"
    assert farma.store_type == "farmacia"
    assert farma.is_full_basket is False
    assert farma.zona_amba == "caba"
    assert dia.external_id == "node/5005"
    assert dia.chain_id == "dia"
