"""Tests unitaires du parser et de l'extraction du zip (aucune base, aucun réseau)."""

import io
import zipfile
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from prixpompe.worker.fetcher import _extract_xml
from prixpompe.worker.parser import parse_feed

SAMPLE_XML = """<?xml version="1.0" encoding="ISO-8859-1" standalone="yes"?>
<pdv_liste>
  <pdv id="1000001" latitude="4620114" longitude="519791" cp="01000" pop="R">
    <adresse>596 Avenue de Trévoux</adresse>
    <ville>Saint-Denis-lès-Bourg</ville>
    <prix nom="Gazole" id="1" maj="2026-07-01 14:30:00" valeur="1.789"/>
    <prix nom="SP98" id="6" maj="2026-12-03 08:00:00" valeur="1.999"/>
  </pdv>
  <pdv id="2000002" latitude="4500000" longitude="500000" cp="69000" pop="A">
    <adresse>Aire de repos</adresse>
    <ville>Lyon</ville>
  </pdv>
</pdv_liste>
""".encode("iso-8859-1")


def make_feed(pdv_xml: str) -> bytes:
    return f'<?xml version="1.0" encoding="UTF-8"?><pdv_liste>{pdv_xml}</pdv_liste>'.encode()


def test_parse_station_fields():
    stations, _ = parse_feed(SAMPLE_XML)

    station = stations[0]
    assert station.id == 1000001
    assert station.city == "Saint-Denis-lès-Bourg"  # accents décodés depuis l'ISO-8859-1
    assert station.latitude == pytest.approx(46.20114)  # degrés x 100 000 -> degrés
    assert station.longitude == pytest.approx(5.19791)
    assert station.is_highway is False
    assert stations[1].is_highway is True  # pop="A" = autoroute


def test_station_without_price_is_kept():
    stations, prices = parse_feed(SAMPLE_XML)
    assert len(stations) == 2
    assert {p.station_id for p in prices} == {1000001}


def test_price_is_exact_decimal():
    _, prices = parse_feed(SAMPLE_XML)
    assert prices[0].price == Decimal("1.789")


@pytest.mark.parametrize(
    ("maj", "expected_utc_hour"),
    [
        ("2026-07-01 14:30:00", 12),  # été : Paris = UTC+2
        ("2026-12-03 08:00:00", 7),  # hiver : Paris = UTC+1
    ],
)
def test_dates_are_paris_time(maj, expected_utc_hour):
    xml = make_feed(
        f'<pdv id="1" latitude="4800000" longitude="200000" cp="75000" pop="R">'
        f'<prix nom="Gazole" maj="{maj}" valeur="1.8"/></pdv>'
    )
    _, prices = parse_feed(xml)
    assert prices[0].updated_at.astimezone(ZoneInfo("UTC")).hour == expected_utc_hour


@pytest.mark.parametrize(
    "bad_price",
    [
        '<prix nom="Kérosène" maj="2026-12-03 08:00:00" valeur="1.8"/>',  # carburant inconnu
        '<prix nom="Gazole" maj="2026-12-03 08:00:00" valeur="1789"/>',  # prix aberrant
        '<prix nom="Gazole" maj="2026-12-03 08:00:00" valeur="abc"/>',  # pas un nombre
        '<prix nom="Gazole" maj="03/12/2026" valeur="1.8"/>',  # mauvais format de date
        '<prix nom="Gazole" valeur="1.8"/>',  # date absente
    ],
)
def test_invalid_price_is_skipped_but_station_kept(bad_price):
    xml = make_feed(
        f'<pdv id="1" latitude="4800000" longitude="200000" cp="75000" pop="R">'
        f'{bad_price}<prix nom="SP98" maj="2026-12-03 08:00:00" valeur="1.9"/></pdv>'
    )
    stations, prices = parse_feed(xml)
    assert len(stations) == 1
    assert [p.fuel for p in prices] == ["SP98"]  # seul le prix valide reste


def test_station_with_invalid_coordinates_is_skipped():
    xml = make_feed(
        '<pdv id="1" latitude="99999999" longitude="200000" cp="75000" pop="R"></pdv>'
        '<pdv id="2" latitude="4800000" longitude="200000" cp="75000" pop="R"></pdv>'
    )
    stations, _ = parse_feed(xml)
    assert [s.id for s in stations] == [2]


def _zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def test_extract_xml_from_zip():
    assert _extract_xml(_zip({"flux.xml": b"<pdv_liste/>"})) == b"<pdv_liste/>"


def test_extract_xml_rejects_zip_without_xml():
    with pytest.raises(zipfile.BadZipFile):
        _extract_xml(_zip({"lisezmoi.txt": b"rien"}))


def test_parse_real_datetime_type():
    _, prices = parse_feed(SAMPLE_XML)
    assert isinstance(prices[0].updated_at, datetime)
    assert prices[0].updated_at.tzinfo is not None  # jamais de date "naïve"
