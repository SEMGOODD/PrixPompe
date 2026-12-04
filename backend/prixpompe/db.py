import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from prixpompe.config import get_settings


def connect(app_name: str = "prixpompe") -> psycopg.Connection:
    return psycopg.connect(get_settings().database_url, application_name=app_name)


def create_pool(app_name: str) -> ConnectionPool:
    settings = get_settings()
    return ConnectionPool(
        conninfo=settings.database_url,
        kwargs={"application_name": app_name, "row_factory": dict_row},
        min_size=1,
        max_size=settings.db_pool_max_size,
        open=False,
    )
