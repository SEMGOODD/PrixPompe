"""Chargement en masse dans PostgreSQL : COPY vers des tables temporaires, puis SQL."""

from dataclasses import dataclass

import psycopg

from prixpompe.worker.parser import Price, Station


@dataclass(frozen=True)
class LoadStats:
    stations_upserted: int
    prices_inserted: int
    current_updated: int
    current_deleted: int


def load(conn: psycopg.Connection, stations: list[Station], prices: list[Price]) -> LoadStats:
    """Tout se fait dans UNE transaction : soit tout passe, soit rien."""
    with conn.transaction(), conn.cursor() as cur:
        _copy_to_temp_tables(cur, stations, prices)
        stations_upserted = _upsert_stations(cur)
        prices_inserted = _insert_price_history(cur)
        current_updated = _upsert_current_prices(cur)
        current_deleted = _delete_stale_current_prices(cur)

    return LoadStats(stations_upserted, prices_inserted, current_updated, current_deleted)


def _copy_to_temp_tables(cur: psycopg.Cursor, stations: list[Station], prices: list[Price]) -> None:
    cur.execute("""
        CREATE TEMP TABLE tmp_stations (
            id BIGINT, address TEXT, city TEXT, postal_code TEXT,
            is_highway BOOLEAN, latitude DOUBLE PRECISION, longitude DOUBLE PRECISION
        ) ON COMMIT DROP
    """)
    cur.execute("""
        CREATE TEMP TABLE tmp_prices (
            station_id BIGINT, fuel TEXT, price NUMERIC(5, 3), updated_at TIMESTAMPTZ
        ) ON COMMIT DROP
    """)

    with cur.copy(
        "COPY tmp_stations (id, address, city, postal_code, is_highway, latitude, longitude)"
        " FROM STDIN"
    ) as copy:
        for s in stations:
            copy.write_row(
                (s.id, s.address, s.city, s.postal_code, s.is_highway, s.latitude, s.longitude)
            )

    with cur.copy("COPY tmp_prices (station_id, fuel, price, updated_at) FROM STDIN") as copy:
        for p in prices:
            copy.write_row((p.station_id, p.fuel, p.price, p.updated_at))


def _upsert_stations(cur: psycopg.Cursor) -> int:
    cur.execute("""
        INSERT INTO stations (id, address, city, postal_code, is_highway, location)
        SELECT id, address, city, postal_code, is_highway,
               ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
        FROM tmp_stations
        ON CONFLICT (id) DO UPDATE SET
            address     = EXCLUDED.address,
            city        = EXCLUDED.city,
            postal_code = EXCLUDED.postal_code,
            is_highway  = EXCLUDED.is_highway,
            location    = EXCLUDED.location,
            updated_at  = now()
        -- on ne réécrit la ligne que si quelque chose a vraiment changé
        WHERE (stations.address, stations.city, stations.postal_code,
               stations.is_highway, stations.location::text)
              IS DISTINCT FROM
              (EXCLUDED.address, EXCLUDED.city, EXCLUDED.postal_code,
               EXCLUDED.is_highway, EXCLUDED.location::text)
    """)
    return cur.rowcount


def _insert_price_history(cur: psycopg.Cursor) -> int:
    cur.execute("""
        INSERT INTO prices (station_id, fuel, price, updated_at)
        SELECT station_id, fuel, price, updated_at FROM tmp_prices
        ON CONFLICT DO NOTHING
    """)
    return cur.rowcount


def _upsert_current_prices(cur: psycopg.Cursor) -> int:
    cur.execute("""
        INSERT INTO current_prices (station_id, fuel, price, updated_at)
        SELECT station_id, fuel, price, updated_at FROM tmp_prices
        ON CONFLICT (station_id, fuel) DO UPDATE SET
            price      = EXCLUDED.price,
            updated_at = EXCLUDED.updated_at
        WHERE EXCLUDED.updated_at > current_prices.updated_at
    """)
    return cur.rowcount


def _delete_stale_current_prices(cur: psycopg.Cursor) -> int:
    cur.execute("""
        DELETE FROM current_prices c
        WHERE NOT EXISTS (
            SELECT 1 FROM tmp_prices t
            WHERE t.station_id = c.station_id AND t.fuel = c.fuel
        )
    """)
    return cur.rowcount
