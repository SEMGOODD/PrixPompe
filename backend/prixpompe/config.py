"Configuration de l'application"

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str
    feed_url: str = "https://donnees.roulez-eco.fr/opendata/instantane"

    fetch_interval_seconds: int = 600
    http_timeout_seconds: float = 60.0
    min_expected_stations: int = 5000
    db_pool_max_size: int = 10
    max_alerts_per_target: int = 10

    alert_check_interval_seconds: int = 600
    alert_cooldown_hours: int = 24
    alert_max_price_age_days: int = 3

    telegram_bot_token: SecretStr | None = None
    telegram_api_base: str = "https://api.telegram.org"

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    smtp_starttls: bool = False
    smtp_from: str = "PrixPompe <alertes@prixpompe.local>"

    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
