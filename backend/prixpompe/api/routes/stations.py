"""Routes : recherche de stations autour d'un point, détail d'une station."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from prixpompe.api.deps import Conn
from prixpompe.api.schemas import Fuel, NearbyStation, StationDetail

router = APIRouter(prefix="/stations", tags=["stations"])

STATION_COLUMNS = """
    s.id, s.address, s.city, s.postal_code, s.is_highway,
    ST_Y(s.location::geometry) AS latitude,
    ST_X(s.location::geometry) AS longitude
"""


@router.get("", response_model=list[NearbyStation])
def nearby_stations(
    conn: Conn,
    lat: Annotated[float, Query(ge=-90, le=90, description="Latitude du centre")],
    lon: Annotated[float, Query(ge=-180, le=180, description="Longitude du centre")],
    fuel: Annotated[Fuel, Query(description="Carburant dont on veut le prix")],
    radius_m: Annotated[int, Query(ge=100, le=50_000, description="Rayon en mètres")] = 5000,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    """Stations dans le rayon qui vendent ce carburant, de la moins chère à la plus chère."""
    rows = conn.execute(
        f"""
        WITH me AS (
            SELECT ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography AS point
        )
        SELECT {STATION_COLUMNS},
               round(ST_Distance(s.location, me.point))::int AS distance_m,
               c.price, c.updated_at
        FROM stations s
        JOIN current_prices c ON c.station_id = s.id AND c.fuel = %(fuel)s
        CROSS JOIN me
        WHERE ST_DWithin(s.location, me.point, %(radius_m)s)
        ORDER BY c.price, distance_m
        LIMIT %(limit)s
        """,
        {"lat": lat, "lon": lon, "fuel": fuel, "radius_m": radius_m, "limit": limit},
    ).fetchall()
    return rows


@router.get("/{station_id}", response_model=StationDetail)
def station_detail(station_id: int, conn: Conn):
    """Une station et le prix actuel de chacun de ses carburants."""
    station = conn.execute(
        f"SELECT {STATION_COLUMNS} FROM stations s WHERE s.id = %s", (station_id,)
    ).fetchone()
    if station is None:
        raise HTTPException(status_code=404, detail="Station introuvable")

    prices = conn.execute(
        "SELECT fuel, price, updated_at FROM current_prices WHERE station_id = %s ORDER BY fuel",
        (station_id,),
    ).fetchall()
    return {**station, "prices": prices}
