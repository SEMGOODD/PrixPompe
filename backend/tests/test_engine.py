"""Tests du moteur d'alertes : logique pure (unitaire) et requête SQL (intégration)."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from prixpompe.alerts import engine
from prixpompe.alerts.engine import AlertMatch, MatchedStation, format_message, process_alerts
from prixpompe.alerts.notifiers.errors import DeliveryError, PermanentDeliveryError
from tests.conftest import insert_price, insert_station

NOW = datetime.now(UTC)


def make_match(alert_id: int = 1, channel: str = "telegram") -> AlertMatch:
    return AlertMatch(
        alert_id=alert_id,
        fuel="Gazole",
        threshold=Decimal("1.800"),
        channel=channel,
        target="12345",
        stations=[
            MatchedStation(1, "1 rue A", "Paris", Decimal("1.749"), 1250, NOW),
            MatchedStation(2, "2 rue B", "Paris", Decimal("1.790"), 800, NOW),
        ],
    )


# ---------------------------------------------------------------------------
# Tests unitaires : pas de base, pas de réseau
# ---------------------------------------------------------------------------


def test_format_message():
    subject, text = format_message(make_match(), cooldown_hours=24)

    assert subject == "⛽ Gazole à 1,749 € près de chez vous"
    assert "Votre seuil : 1,800 €" in text
    assert "• 1,749 € — 1 rue A, Paris (1,2 km)" in text
    assert "24 h" in text


class FakeNotifier:
    """Remplace Telegram/email : enregistre les appels, ou lève l'erreur demandée."""

    def __init__(self, error: Exception | None = None):
        self.error = error
        self.calls: list[tuple[str, str, str]] = []

    def __call__(self, target: str, subject: str, text: str) -> None:
        self.calls.append((target, subject, text))
        if self.error:
            raise self.error


@pytest.fixture
def fake_db(monkeypatch):
    """Remplace les accès base du moteur et enregistre ce qui aurait été écrit."""
    written = {"notified": [], "deactivated": []}
    monkeypatch.setattr(engine, "find_matches", lambda conn, cooldown, max_age: [make_match()])
    monkeypatch.setattr(engine, "mark_notified", lambda conn, i: written["notified"].append(i))
    monkeypatch.setattr(engine, "deactivate", lambda conn, i: written["deactivated"].append(i))
    return written


def test_successful_send_marks_alert_as_notified(fake_db):
    notifier = FakeNotifier()

    stats = process_alerts(None, {"telegram": notifier}, cooldown_hours=24, max_price_age_days=3)

    assert len(notifier.calls) == 1
    assert notifier.calls[0][0] == "12345"
    assert fake_db == {"notified": [1], "deactivated": []}
    assert (stats.sent, stats.failed, stats.deactivated) == (1, 0, 0)


def test_permanent_error_deactivates_alert(fake_db):
    notifier = FakeNotifier(PermanentDeliveryError("bot bloqué"))

    stats = process_alerts(None, {"telegram": notifier}, cooldown_hours=24, max_price_age_days=3)

    assert fake_db == {"notified": [], "deactivated": [1]}
    assert stats.deactivated == 1


def test_temporary_error_leaves_alert_untouched_for_retry(fake_db):
    notifier = FakeNotifier(DeliveryError("Telegram 500"))

    stats = process_alerts(None, {"telegram": notifier}, cooldown_hours=24, max_price_age_days=3)

    assert fake_db == {"notified": [], "deactivated": []}  # sera retentée au prochain cycle
    assert stats.failed == 1


# ---------------------------------------------------------------------------
# Tests d'intégration : la requête SQL de find_matches
# ---------------------------------------------------------------------------

PARIS = (48.8530, 2.3499)


def create_alert(conn, threshold="1.800", radius_m=5000, last_notified_at=None) -> int:
    return conn.execute(
        """
        INSERT INTO alerts (fuel, threshold, location, radius_m, channel, target,
                            token_hash, last_notified_at)
        VALUES ('Gazole', %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, %s,
                'telegram', '12345', 'hash', %s)
        RETURNING id
        """,
        (threshold, PARIS[1], PARIS[0], radius_m, last_notified_at),
    ).fetchone()[0]


def test_find_matches_returns_cheap_nearby_stations_only(db_conn):
    insert_station(db_conn, 1, 48.8600, 2.3500)  # ~800 m, sous le seuil
    insert_station(db_conn, 2, 48.8600, 2.3600)  # ~1,3 km, au-dessus du seuil
    insert_station(db_conn, 3, 45.7640, 4.8357)  # Lyon, sous le seuil mais trop loin
    insert_price(db_conn, 1, "Gazole", "1.750", NOW)
    insert_price(db_conn, 2, "Gazole", "1.850", NOW)
    insert_price(db_conn, 3, "Gazole", "1.500", NOW)
    alert_id = create_alert(db_conn)

    matches = engine.find_matches(db_conn, cooldown_hours=24, max_price_age_days=3)

    assert [m.alert_id for m in matches] == [alert_id]
    assert [s.station_id for s in matches[0].stations] == [1]


def test_find_matches_ignores_stale_prices(db_conn):
    insert_station(db_conn, 1, 48.8600, 2.3500)
    insert_price(db_conn, 1, "Gazole", "1.500", NOW - timedelta(days=30))  # prix abandonné
    create_alert(db_conn)

    assert engine.find_matches(db_conn, cooldown_hours=24, max_price_age_days=3) == []


def test_find_matches_respects_cooldown(db_conn):
    insert_station(db_conn, 1, 48.8600, 2.3500)
    insert_price(db_conn, 1, "Gazole", "1.700", NOW)
    create_alert(db_conn, last_notified_at=NOW - timedelta(hours=2))  # notifiée il y a 2 h

    assert engine.find_matches(db_conn, cooldown_hours=24, max_price_age_days=3) == []
    assert len(engine.find_matches(db_conn, cooldown_hours=1, max_price_age_days=3)) == 1
