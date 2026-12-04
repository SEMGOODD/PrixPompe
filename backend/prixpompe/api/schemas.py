"""Modèles Pydantic : la forme exacte du JSON en entrée et en sortie de l'API."""

import re
from datetime import datetime
from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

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


class PricePoint(BaseModel):
    price: float
    updated_at: datetime


class Trend(BaseModel):
    fuel: Fuel
    days: int
    current_price: float
    reference_price: float
    change: float
    direction: Literal["up", "down", "stable"]


class DayOfWeekPrice(BaseModel):
    day: int
    day_name: str
    avg_price: float


class BestDay(BaseModel):
    fuel: Fuel
    weeks: int
    best_day: DayOfWeekPrice
    days: list[DayOfWeekPrice]


TELEGRAM_CHAT_ID = re.compile(r"-?\d{1,20}")
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class AlertCreate(BaseModel):
    fuel: Fuel
    threshold: Decimal = Field(gt=0, lt=5, decimal_places=3, description="Seuil en €/L")
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    radius_m: int = Field(ge=500, le=50_000)
    channel: Literal["telegram", "email"]
    target: str = Field(min_length=1, max_length=254, description="chat_id Telegram ou email")

    @model_validator(mode="after")
    def check_target_matches_channel(self) -> Self:
        if self.channel == "telegram" and not TELEGRAM_CHAT_ID.fullmatch(self.target):
            raise ValueError("pour Telegram, target doit être un chat_id numérique")
        if self.channel == "email" and not EMAIL.fullmatch(self.target):
            raise ValueError("adresse email invalide")
        return self


class Alert(BaseModel):
    id: int
    fuel: Fuel
    threshold: float
    latitude: float
    longitude: float
    radius_m: int
    channel: Literal["telegram", "email"]
    target: str
    active: bool
    last_notified_at: datetime | None
    created_at: datetime


class AlertCreated(Alert):
    manage_token: str = Field(description="À conserver : seul moyen de gérer cette alerte")
