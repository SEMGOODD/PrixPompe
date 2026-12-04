"""Fixtures pytest partagées par tous les fichiers de tests."""

import os
from datetime import datetime

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture
def db_conn():
    """Connexion à une base de TEST, vidée avant chaque test.

    Sans TEST_DATABASE_URL, les tests qui l'utilisent sont ignorés (skip) :
    les tests unitaires, eux, tournent toujours.
    """
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL non défini : test d'intégration ignoré")

    dbname = conninfo_to_dict(TEST_DATABASE_URL).get("dbname", "")
    if not dbname.endswith("_test"):
        pytest.fail(f"La base de test doit finir par '_test' (reçu : {dbname!r})")

    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as conn:
        conn.execute("TRUNCATE alerts, current_prices, prices, stations RESTART IDENTITY")
        yield conn


def insert_station(conn: psycopg.Connection, station_id: int, lat: float, lon: float) -> None:
    conn.execute(
        """
        INSERT INTO stations (id, address, city, postal_code, location)
        VALUES (%s, 'Adresse test', 'Ville test', '75000',
                ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography)
        """,
        (station_id, lon, lat),
    )


def insert_price(
    conn: psycopg.Connection,
    station_id: int,
    fuel: str,
    price: str,
    updated_at: datetime,
    current: bool = True,
) -> None:
    """Ajoute un prix à l'historique, et (par défaut) le définit comme prix courant."""
    conn.execute(
        "INSERT INTO prices VALUES (%s, %s, %s, %s)", (station_id, fuel, price, updated_at)
    )
    if current:
        conn.execute(
            """
            INSERT INTO current_prices VALUES (%s, %s, %s, %s)
            ON CONFLICT (station_id, fuel) DO UPDATE
                SET price = EXCLUDED.price, updated_at = EXCLUDED.updated_at
            """,
            (station_id, fuel, price, updated_at),
        )
