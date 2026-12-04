"""Modèles Pydantic : la forme exacte du JSON en entrée et en sortie de l'API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Fuel = Literal["Gazole", "SP95", "SP98", "E10", "E85", "GPLc"]


class FuelPrice(BaseModel):
    fuel: Fuel
    price: float
    updated_at: datetime


class Station(BaseModel):
    id: int
    address: str
    city: str
    postal_code: str
    is_highway: bool
    latitude: float
    longitude: float


class NearbyStation(Station):
    distance_m: int
    price: float
    updated_at: datetime


class StationDetail(Station):
    prices: list[FuelPrice]
