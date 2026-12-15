import psycopg

from .config import Settings


def check_database(settings: Settings) -> None:
    with psycopg.connect(settings.database_url, connect_timeout=2) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
