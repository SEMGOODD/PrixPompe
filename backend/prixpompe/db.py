import psycopg

from prixpompe.config import get_settings


def connect(app_name: str = "prixpompe") -> psycopg.Connection:
    return psycopg.connect(get_settings().database_url, application_name=app_name)