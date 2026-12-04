"""Tests d'intégration du chargement en base (nécessitent TEST_DATABASE_URL)."""

from datetime import UTC, datetime
from decimal import Decimal

from prixpompe.worker.loader import load
from prixpompe.worker.parser import Price, Station

T1 = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
T2 = datetime(2026, 12, 2, 8, 0, tzinfo=UTC)

STATION = Station(
    id=1,
    address="1 rue A",
    city="Paris",
    postal_code="75001",
    is_highway=False,
    latitude=48.86,
    longitude=2.35,
)


def test_load_is_idempotent(db_conn):
    prices = [Price(1, "Gazole", Decimal("1.800"), T1)]

    first = load(db_conn, [STATION], prices)
    second = load(db_conn, [STATION], prices)

    assert first.prices_inserted == 1
    assert second.stations_upserted == 0  # rien n'a changé -> aucune réécriture
    assert second.prices_inserted == 0  # pas de doublon dans l'historique
    assert db_conn.execute("SELECT count(*) FROM prices").fetchone()[0] == 1


def test_price_change_goes_to_history_and_current(db_conn):
    load(db_conn, [STATION], [Price(1, "Gazole", Decimal("1.800"), T1)])
    stats = load(db_conn, [STATION], [Price(1, "Gazole", Decimal("1.750"), T2)])

    assert stats.prices_inserted == 1
    assert db_conn.execute("SELECT count(*) FROM prices").fetchone()[0] == 2
    current = db_conn.execute("SELECT price FROM current_prices").fetchone()[0]
    assert current == Decimal("1.750")


def test_fuel_missing_from_feed_is_removed_from_current(db_conn):
    load(
        db_conn,
        [STATION],
        [Price(1, "Gazole", Decimal("1.8"), T1), Price(1, "SP98", Decimal("1.9"), T1)],
    )
    stats = load(db_conn, [STATION], [Price(1, "Gazole", Decimal("1.8"), T1)])

    assert stats.current_deleted == 1
    fuels = db_conn.execute("SELECT fuel FROM current_prices").fetchall()
    assert fuels == [("Gazole",)]
    assert db_conn.execute("SELECT count(*) FROM prices").fetchone()[0] == 2
