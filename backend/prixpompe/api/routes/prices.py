"""Routes : historique, tendance et meilleur jour de la semaine pour une station."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from prixpompe.api.deps import Conn
from prixpompe.api.schemas import BestDay, Fuel, PricePoint, Trend

router = APIRouter(prefix="/stations/{station_id}", tags=["prix"])

DAY_NAMES = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


@router.get("/history", response_model=list[PricePoint])
def price_history(
    station_id: int,
    conn: Conn,
    fuel: Annotated[Fuel, Query()],
    days: Annotated[int, Query(ge=1, le=365)] = 30,
):
    """Tous les changements de prix sur la période.

    On ajoute le dernier prix AVANT la période : c'est le prix en vigueur au début
    de la fenêtre, sans lui la courbe commencerait "dans le vide".
    """
    return conn.execute(
        """
        (SELECT price, updated_at FROM prices
         WHERE station_id = %(id)s AND fuel = %(fuel)s
           AND updated_at < now() - make_interval(days => %(days)s)
         ORDER BY updated_at DESC
         LIMIT 1)
        UNION ALL
        (SELECT price, updated_at FROM prices
         WHERE station_id = %(id)s AND fuel = %(fuel)s
           AND updated_at >= now() - make_interval(days => %(days)s))
        ORDER BY updated_at
        """,
        {"id": station_id, "fuel": fuel, "days": days},
    ).fetchall()


@router.get("/trend", response_model=Trend)
def price_trend(
    station_id: int,
    conn: Conn,
    fuel: Annotated[Fuel, Query()],
    days: Annotated[int, Query(ge=1, le=90)] = 7,
):
    """Le prix monte-t-il ? Compare le prix actuel à celui en vigueur il y a N jours."""
    row = conn.execute(
        """
        SELECT c.price AS current_price,
               COALESCE(
                   (SELECT p.price FROM prices p
                    WHERE p.station_id = c.station_id AND p.fuel = c.fuel
                      AND p.updated_at <= now() - make_interval(days => %(days)s)
                    ORDER BY p.updated_at DESC
                    LIMIT 1),
                   -- station plus récente que la période : on prend son 1er prix connu
                   (SELECT p.price FROM prices p
                    WHERE p.station_id = c.station_id AND p.fuel = c.fuel
                    ORDER BY p.updated_at
                    LIMIT 1)
               ) AS reference_price
        FROM current_prices c
        WHERE c.station_id = %(id)s AND c.fuel = %(fuel)s
        """,
        {"id": station_id, "fuel": fuel, "days": days},
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=404, detail="Pas de prix pour cette station et ce carburant"
        )

    change = row["current_price"] - row["reference_price"]
    direction = "up" if change > 0 else "down" if change < 0 else "stable"
    return {
        "fuel": fuel,
        "days": days,
        "current_price": row["current_price"],
        "reference_price": row["reference_price"],
        "change": change,
        "direction": direction,
    }


@router.get("/best-day", response_model=BestDay)
def best_day(
    station_id: int,
    conn: Conn,
    fuel: Annotated[Fuel, Query()],
    weeks: Annotated[int, Query(ge=1, le=52)] = 8,
):
    """Jour de la semaine où cette station est, en moyenne, la moins chère."""
    rows = conn.execute(
        """
        WITH daily AS (
            -- Un point par jour (heure de Paris), même les jours sans changement :
            -- time_bucket_gapfill crée les jours manquants,
            -- locf ("last observation carried forward") y recopie le dernier prix connu.
            SELECT
                time_bucket_gapfill(
                    '1 day', updated_at, 'Europe/Paris',
                    now() - make_interval(weeks => %(weeks)s), now()
                ) AS day,
                locf(
                    last(price, updated_at),
                    -- prix en vigueur AVANT la période, pour remplir les premiers jours
                    (SELECT price FROM prices
                     WHERE station_id = %(id)s AND fuel = %(fuel)s
                       AND updated_at < now() - make_interval(weeks => %(weeks)s)
                     ORDER BY updated_at DESC
                     LIMIT 1)
                ) AS price
            FROM prices
            WHERE station_id = %(id)s AND fuel = %(fuel)s
              AND updated_at >= now() - make_interval(weeks => %(weeks)s)
              AND updated_at < now()
            GROUP BY 1
        )
        SELECT extract(isodow FROM day AT TIME ZONE 'Europe/Paris')::int AS day,
               round(avg(price), 3) AS avg_price
        FROM daily
        WHERE price IS NOT NULL
        GROUP BY 1
        ORDER BY 1
        """,
        {"id": station_id, "fuel": fuel, "weeks": weeks},
    ).fetchall()
    if not rows:
        raise HTTPException(
            status_code=404, detail="Pas d'historique pour cette station et ce carburant"
        )

    days = [
        {"day": r["day"], "day_name": DAY_NAMES[r["day"] - 1], "avg_price": r["avg_price"]}
        for r in rows
    ]
    return {
        "fuel": fuel,
        "weeks": weeks,
        "best_day": min(days, key=lambda d: d["avg_price"]),
        "days": days,
    }
