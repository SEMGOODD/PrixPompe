"""Point d'entrée du moteur d'alertes : vérifie les alertes toutes les N secondes."""

import argparse
import logging
import signal
import threading
import time

from prixpompe.alerts.engine import EngineStats, Notifier, process_alerts
from prixpompe.alerts.notifiers.email import send_email
from prixpompe.alerts.notifiers.telegram import send_telegram
from prixpompe.config import get_settings
from prixpompe.db import connect

logger = logging.getLogger("prixpompe.alerts")

NOTIFIERS: dict[str, Notifier] = {
    "telegram": send_telegram,
    "email": send_email,
}

ENGINE_LOCK_ID = 727_001

stop_event = threading.Event()


def run_once() -> EngineStats | None:
    settings = get_settings()
    started = time.monotonic()

    with connect("prixpompe-alerts") as conn:
        conn.autocommit = True  # chaque UPDATE est validé immédiatement

        locked = conn.execute("SELECT pg_try_advisory_lock(%s)", (ENGINE_LOCK_ID,)).fetchone()[0]
        if not locked:
            logger.warning("Un autre moteur d'alertes est en cours, cycle ignoré")
            return None
        try:
            stats = process_alerts(
                conn,
                NOTIFIERS,
                cooldown_hours=settings.alert_cooldown_hours,
                max_price_age_days=settings.alert_max_price_age_days,
            )
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (ENGINE_LOCK_ID,))

    logger.info(
        "Cycle d'alertes en %.1f s : %d déclenchées, %d envoyées, %d échecs, %d désactivées",
        time.monotonic() - started,
        stats.triggered,
        stats.sent,
        stats.failed,
        stats.deactivated,
    )
    return stats


def run_forever(interval: int) -> None:
    next_run = time.monotonic()
    while not stop_event.is_set():
        try:
            run_once()
        except Exception:
            logger.exception("Échec du cycle d'alertes")
        next_run += interval
        stop_event.wait(max(0.0, next_run - time.monotonic()))
    logger.info("Arrêt propre du moteur d'alertes")


def _handle_stop_signal(signum, _frame) -> None:
    logger.info("Signal %s reçu, arrêt après le cycle en cours", signal.Signals(signum).name)
    stop_event.set()


def main() -> None:
    parser = argparse.ArgumentParser(description="Moteur d'alertes PrixPompe")
    parser.add_argument("--once", action="store_true", help="un seul cycle puis quitter")
    args = parser.parse_args()

    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if args.once:
        run_once()
        return

    signal.signal(signal.SIGTERM, _handle_stop_signal)
    signal.signal(signal.SIGINT, _handle_stop_signal)
    run_forever(settings.alert_check_interval_seconds)


if __name__ == "__main__":
    main()
