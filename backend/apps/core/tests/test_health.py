from unittest.mock import patch

import pytest
from django.contrib.gis.geos import Point
from django.db import connection
from django.test import Client


@pytest.mark.django_db
def test_healthcheck_returns_ok_with_postgis_and_cache() -> None:
    client = Client()
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["db"] == "ok"
    assert payload["cache"] == "ok"
    assert payload["postgis"] is not None
    assert payload["postgis"][0].isdigit()


@pytest.mark.django_db
def test_postgis_distance_computation_works() -> None:
    obelisco = Point(-58.3816, -34.6037, srid=4326)
    palermo = Point(-58.4258, -34.5889, srid=4326)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT ST_Distance(%s::geography, %s::geography);",
            [obelisco.ewkt, palermo.ewkt],
        )
        distance_meters = cursor.fetchone()[0]
    assert 4000 < distance_meters < 5000


@pytest.mark.django_db
def test_healthcheck_returns_503_on_db_error_without_leaking_details() -> None:
    client = Client()
    with patch("apps.core.api.connection.cursor", side_effect=RuntimeError("secret db details")):
        response = client.get("/api/health")
    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["db"] == "error"
    assert payload["postgis"] is None
    assert "secret db details" not in response.content.decode()


@pytest.mark.django_db
def test_healthcheck_returns_503_on_cache_error() -> None:
    client = Client()
    with patch("apps.core.api.cache") as mock_cache:
        mock_cache._cache.get_client.return_value.ping.side_effect = RuntimeError("cache down")
        mock_cache.set.side_effect = RuntimeError("cache down")
        response = client.get("/api/health")
    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["cache"] == "error"


def test_meta_endpoint_returns_argentina_timezone() -> None:
    client = Client()
    response = client.get("/api/meta")
    assert response.status_code == 200
    assert response.json() == {
        "service": "santoahorro-api",
        "version": "0.1.0",
        "timezone": "America/Argentina/Buenos_Aires",
    }
