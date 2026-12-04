"""Tests de l'API : validation (sans base) et routes complètes (intégration)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from prixpompe.api.deps import get_conn
from prixpompe.api.main import app
from prixpompe.config import get_settings
from tests.conftest import TEST_DATABASE_URL, insert_price, insert_station

NOW = datetime.now(UTC)

VALID_ALERT = {
    "fuel": "Gazole",
    "threshold": 1.75,
    "latitude": 48.853,
    "longitude": 2.3499,
    "radius_m": 5000,
    "channel": "telegram",
    "target": "123456789",
}


# ---------------------------------------------------------------------------
# Tests sans base
# ---------------------------------------------------------------------------


@pytest.fixture
def client_without_db():
    app.dependency_overrides[get_conn] = lambda: None
    yield TestClient(app)  # sans "with" : le lifespan (et donc le pool) ne démarre pas
    app.dependency_overrides.clear()


def test_health(client_without_db):
    response = client_without_db.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "query",
    [
        "lat=200&lon=2.35&fuel=Gazole",  # latitude impossible
        "lat=48.85&lon=2.35&fuel=Diesel",  # carburant inconnu
        "lat=48.85&lon=2.35&fuel=Gazole&radius_m=999999",  # rayon trop grand
        "lon=2.35&fuel=Gazole",  # latitude manquante
    ],
)
def test_nearby_rejects_invalid_parameters(client_without_db, query):
    assert client_without_db.get(f"/stations?{query}").status_code == 422


@pytest.mark.parametrize(
    "override",
    [
        {"target": "@pseudo"},  # chat_id Telegram non numérique
        {"channel": "email", "target": "pas-un-email"},
        {"threshold": 1.7512},
        {"radius_m": 100},  # rayon trop petit
    ],
)
def test_create_alert_rejects_invalid_body(client_without_db, override):
    response = client_without_db.post("/alerts", json={**VALID_ALERT, **override})
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Tests d'intégration : vraie API + vraie base de test
# ---------------------------------------------------------------------------


@pytest.fixture
def client(db_conn, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    get_settings.cache_clear()  # relire la config avec la base de test
    with TestClient(app) as test_client:  # "with" : démarre le lifespan (pool)
        yield test_client
    get_settings.cache_clear()


def test_nearby_sorted_by_price_within_radius(client, db_conn):
    insert_station(db_conn, 1, 48.8600, 2.3500)
    insert_station(db_conn, 2, 48.8550, 2.3550)
    insert_station(db_conn, 3, 45.7640, 4.8357)  # Lyon
    insert_price(db_conn, 1, "Gazole", "1.900", NOW)
    insert_price(db_conn, 2, "Gazole", "1.800", NOW)
    insert_price(db_conn, 3, "Gazole", "1.500", NOW)

    response = client.get("/stations?lat=48.853&lon=2.3499&fuel=Gazole&radius_m=3000")

    assert response.status_code == 200
    assert [s["id"] for s in response.json()] == [2, 1]  # Lyon exclue, tri par prix


def test_station_detail_not_found(client):
    assert client.get("/stations/999").status_code == 404


def test_trend_detects_price_increase(client, db_conn):
    insert_station(db_conn, 1, 48.86, 2.35)
    insert_price(db_conn, 1, "Gazole", "1.800", NOW - timedelta(days=10), current=False)
    insert_price(db_conn, 1, "Gazole", "1.850", NOW - timedelta(days=1))

    body = client.get("/stations/1/trend?fuel=Gazole&days=7").json()

    assert body["reference_price"] == 1.8
    assert body["current_price"] == 1.85
    assert body["direction"] == "up"


def test_alert_lifecycle(client, db_conn):
    created = client.post("/alerts", json=VALID_ALERT)
    assert created.status_code == 201
    alert_id, token = created.json()["id"], created.json()["manage_token"]

    stored = db_conn.execute("SELECT token_hash FROM alerts").fetchone()[0]
    assert stored != token and len(stored) == 64

    assert client.get(f"/alerts/{alert_id}", headers={"X-Alert-Token": token}).status_code == 200
    wrong = {"X-Alert-Token": "x" * 43}
    assert client.get(f"/alerts/{alert_id}", headers=wrong).status_code == 404

    headers = {"X-Alert-Token": token}
    assert client.delete(f"/alerts/{alert_id}", headers=headers).status_code == 204
    assert client.get(f"/alerts/{alert_id}", headers=headers).status_code == 404


def test_alert_quota(client, monkeypatch):
    monkeypatch.setenv("MAX_ALERTS_PER_TARGET", "2")
    get_settings.cache_clear()

    codes = [client.post("/alerts", json=VALID_ALERT).status_code for _ in range(3)]

    assert codes == [201, 201, 409]
