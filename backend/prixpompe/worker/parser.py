"""Transformation du XML officiel en objets Python propres et typés."""

import logging
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

PARIS = ZoneInfo("Europe/Paris")
FUELS = {"Gazole", "SP95", "SP98", "E10", "E85", "GPLc"}
COORD_FACTOR = 100_000  # le flux donne les coordonnées en degrés x 100 000


@dataclass(frozen=True)
class Station:
    id: int
    address: str
    city: str
    postal_code: str
    is_highway: bool
    latitude: float
    longitude: float


@dataclass(frozen=True)
class Price:
    station_id: int
    fuel: str
    price: Decimal
    updated_at: datetime


def parse_feed(xml_bytes: bytes) -> tuple[list[Station], list[Price]]:
    """Parse le XML complet. Les entrées invalides sont ignorées (et comptées)."""
    root = ET.fromstring(xml_bytes)  # lit l'encodage (ISO-8859-1) dans l'en-tête XML

    stations: list[Station] = []
    prices: list[Price] = []
    skipped_stations = skipped_prices = 0

    for pdv in root.iter("pdv"):
        try:
            station = _parse_station(pdv)
        except (TypeError, ValueError) as exc:
            skipped_stations += 1
            logger.debug("Station ignorée (id=%s) : %s", pdv.get("id"), exc)
            continue
        stations.append(station)

        for el in pdv.iter("prix"):
            try:
                prices.append(_parse_price(station.id, el))
            except (TypeError, ValueError, InvalidOperation) as exc:
                skipped_prices += 1
                logger.debug("Prix ignoré (station=%s) : %s", station.id, exc)

    if skipped_stations or skipped_prices:
        logger.warning("Entrées ignorées : %d stations, %d prix", skipped_stations, skipped_prices)
    return stations, prices


def _parse_station(pdv: ET.Element) -> Station:
    latitude = float(pdv.get("latitude")) / COORD_FACTOR
    longitude = float(pdv.get("longitude")) / COORD_FACTOR
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError(f"coordonnées invalides : {latitude}, {longitude}")

    return Station(
        id=int(pdv.get("id")),
        address=(pdv.findtext("adresse") or "").strip(),
        city=(pdv.findtext("ville") or "").strip(),
        postal_code=(pdv.get("cp") or "").strip(),
        is_highway=pdv.get("pop") == "A",
        latitude=latitude,
        longitude=longitude,
    )


def _parse_price(station_id: int, el: ET.Element) -> Price:
    fuel = el.get("nom")
    if fuel not in FUELS:
        raise ValueError(f"carburant inconnu : {fuel}")

    price = Decimal(el.get("valeur"))
    if not (Decimal("0.1") < price < Decimal("10")):
        raise ValueError(f"prix aberrant : {price}")

    # "2026-12-03 14:05:00" en heure de Paris -> datetime avec fuseau horaire
    updated_at = datetime.strptime(el.get("maj"), "%Y-%m-%d %H:%M:%S").replace(tzinfo=PARIS)

    return Price(station_id=station_id, fuel=fuel, price=price, updated_at=updated_at)
