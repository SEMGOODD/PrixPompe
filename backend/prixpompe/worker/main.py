"""Point d'entrée du worker : relève les prix toutes les N secondes."""

import argparse
import logging
import signal
import threading
import time

from prixpompe.config import get_settings
from prixpompe.db import connect
from prixpompe.worker.fetcher import fetch_feed
from prixpompe.worker.loader import LoadStats, load
from prixpompe.worker.parser import parse_feed

logger = logging.getLogger("prixpompe.worker")

stop_event = threading.Event()


class FeedTooSmallError(Exception):
    """Le flux contient trop peu de stations : probablement tronqué ou cassé."""


def run_once() -> LoadStats:
    settings = get_settings()
    started = time.monotonic()

    xml_bytes = fetch_feed(settings.feed_url, timeout=settings.http_timeout_seconds)
    stations, prices = parse_feed(xml_bytes)

    # Garde-fou : un flux à moitié vide supprimerait des prix "courants" à tort
    if len(stations) < settings.min_expected_stations:
        raise FeedTooSmallError(
            f"{len(stations)} stations reçues, minimum attendu : {settings.min_expected_stations}"
        )

    with connect("prixpompe-worker") as conn:
        stats = load(conn, stations, prices)

    logger.info(
        "Relevé OK en %.1f s : %d stations, %d prix lus | %d stations modifiées, "
        "%d nouveaux prix en historique, %d prix courants mis à jour, %d supprimés",
        time.monotonic() - started,
        len(stations),
        len(prices),
        stats.stations_upserted,
        stats.prices_inserted,
        stats.current_updated,
        stats.current_deleted,
    )
    return stats


def run_forever(interval: int) -> None:
    next_run = time.monotonic()
    while not stop_event.is_set():
        try:
            run_once()
        except Exception:
            # Une erreur sur un relevé ne doit pas tuer le worker : on retentera au prochain
            logger.exception("Échec du relevé")

        # Intervalle fixe (pas de dérive) : 10 min entre deux DÉBUTS de relevé
        next_run += interval
        delay = max(0.0, next_run - time.monotonic())
        logger.info("Prochain relevé dans %.0f s", delay)
        stop_event.wait(delay)  # comme sleep(), mais interrompu immédiatement par l'arrêt

    logger.info("Arrêt propre du worker")


def _handle_stop_signal(signum, _frame) -> None:
    logger.info("Signal %s reçu, arrêt après le relevé en cours", signal.Signals(signum).name)
    stop_event.set()


def main() -> None:
    parser = argparse.ArgumentParser(description="Worker de relevé des prix carburants")
    parser.add_argument("--once", action="store_true", help="un seul relevé puis quitter")
    args = parser.parse_args()

    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )

    if args.once:
        run_once()
        return

    signal.signal(signal.SIGTERM, _handle_stop_signal)
    signal.signal(signal.SIGINT, _handle_stop_signal)
    run_forever(settings.fetch_interval_seconds)


if __name__ == "__main__":
    main()
