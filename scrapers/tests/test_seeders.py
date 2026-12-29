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
