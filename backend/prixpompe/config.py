"Configuration de l'application"

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    feed_url: str = "https://donnees.roulez-eco.fr/opendata/instantane"

    fetch_interval_seconds: int = 600
    http_timeout_seconds: float = 60.0
    min_expected_stations: int = 5000
    db_pool_max_size: int = 10
    max_alerts_per_target: int = 10

    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
