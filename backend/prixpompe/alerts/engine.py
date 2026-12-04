"""Moteur d'alertes : trouve les alertes déclenchées et envoie les notifications."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

import psycopg
from psycopg.rows import dict_row

from prixpompe.alerts.notifiers.errors import DeliveryError, PermanentDeliveryError

logger = logging.getLogger(__name__)

Notifier = Callable[[str, str, str], None]

MAX_STATIONS_PER_MESSAGE = 3


@dataclass(frozen=True)
class MatchedStation:
    station_id: int
    address: str
    city: str
    price: Decimal
    distance_m: int
    updated_at: datetime


@dataclass(frozen=True)
class AlertMatch:
    alert_id: int
    fuel: str
    threshold: Decimal
    channel: str
    target: str
    stations: list[MatchedStation]


@dataclass(frozen=True)
class EngineStats:
    triggered: int
    sent: int
    failed: int
    deactivated: int


def find_matches(
    conn: psycopg.Connection, cooldown_hours: int, max_price_age_days: int
) -> list[AlertMatch]:
    """Alertes actives, hors période de silence, avec au moins une station sous le seuil."""
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(
            """
            SELECT a.id AS alert_id, a.fuel, a.threshold, a.channel, a.target,
                   m.station_id, m.address, m.city, m.price, m.distance_m, m.updated_at
            FROM alerts a
            -- LATERAL : pour CHAQUE alerte, on lance cette sous-requête avec SES paramètres
            CROSS JOIN LATERAL (
                SELECT s.id AS station_id, s.address, s.city, c.price, c.updated_at,
                       round(ST_Distance(s.location, a.location))::int AS distance_m
                FROM stations s
                JOIN current_prices c ON c.station_id = s.id AND c.fuel = a.fuel
                WHERE ST_DWithin(s.location, a.location, a.radius_m)
                  AND c.price <= a.threshold
                  AND c.updated_at > now() - make_interval(days => %(max_age)s)
                ORDER BY c.price, distance_m
                LIMIT %(per_alert)s
            ) m
            WHERE a.active
              AND (a.last_notified_at IS NULL
                   OR a.last_notified_at < now() - make_interval(hours => %(cooldown)s))
            ORDER BY a.id, m.price, m.distance_m
            """,
            {
                "max_age": max_price_age_days,
                "per_alert": MAX_STATIONS_PER_MESSAGE,
                "cooldown": cooldown_hours,
            },
        ).fetchall()

    matches: dict[int, AlertMatch] = {}
    for r in rows:
        if r["alert_id"] not in matches:
            matches[r["alert_id"]] = AlertMatch(
                alert_id=r["alert_id"],
                fuel=r["fuel"],
                threshold=r["threshold"],
                channel=r["channel"],
                target=r["target"],
                stations=[],
            )
        matches[r["alert_id"]].stations.append(
            MatchedStation(
                station_id=r["station_id"],
                address=r["address"],
                city=r["city"],
                price=r["price"],
                distance_m=r["distance_m"],
                updated_at=r["updated_at"],
            )
        )
    return list(matches.values())


def _euros(price: Decimal) -> str:
    return f"{price:.3f} €".replace(".", ",")


def _km(distance_m: int) -> str:
    return f"{distance_m / 1000:.1f} km".replace(".", ",")


def format_message(match: AlertMatch, cooldown_hours: int) -> tuple[str, str]:
    """Construit le sujet et le texte de la notification."""
    best = match.stations[0]
    subject = f"⛽ {match.fuel} à {_euros(best.price)} près de chez vous"
    lines = [f"Votre seuil : {_euros(match.threshold)}", ""]
    for s in match.stations:
        lines.append(f"• {_euros(s.price)} — {s.address}, {s.city} ({_km(s.distance_m)})")
    lines += [
        "",
        f"Alerte n°{match.alert_id}. Prochain message dans {cooldown_hours} h au plus tôt.",
    ]
    return subject, "\n".join(lines)


def mark_notified(conn: psycopg.Connection, alert_id: int) -> None:
    conn.execute("UPDATE alerts SET last_notified_at = now() WHERE id = %s", (alert_id,))


def deactivate(conn: psycopg.Connection, alert_id: int) -> None:
    conn.execute("UPDATE alerts SET active = false WHERE id = %s", (alert_id,))


def process_alerts(
    conn: psycopg.Connection,
    notifiers: dict[str, Notifier],
    cooldown_hours: int,
    max_price_age_days: int,
) -> EngineStats:
    matches = find_matches(conn, cooldown_hours, max_price_age_days)
    sent = failed = deactivated = 0

    for match in matches:
        subject, text = format_message(match, cooldown_hours)
        try:
            notifiers[match.channel](match.target, subject, text)
        except PermanentDeliveryError as exc:
            # On logue l'id de l'alerte, jamais le destinataire (donnée personnelle)
            logger.warning("Alerte n°%d désactivée : %s", match.alert_id, exc)
            deactivate(conn, match.alert_id)
            deactivated += 1
            continue
        except DeliveryError as exc:
            logger.error(
                "Échec d'envoi de l'alerte n°%d (nouvel essai au prochain cycle) : %s",
                match.alert_id,
                exc,
            )
            failed += 1
            continue

        mark_notified(conn, match.alert_id)
        sent += 1

    return EngineStats(len(matches), sent, failed, deactivated)
