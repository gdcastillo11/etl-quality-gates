"""Database connection helper."""
import psycopg

from src.config import DATABASE_URL


def connect(url: str = DATABASE_URL) -> psycopg.Connection:
    # With autocommit on, each `with conn.transaction():` block
    # commits on success and rolls back on any exception
    return psycopg.connect(url, autocommit=True)


if __name__ == "__main__":  # smoke test: python -m src.db
    with connect() as conn:
        query = "SELECT sensor_id, unit FROM sensors ORDER BY sensor_id"
        for sensor_id, unit in conn.execute(query):
            print(sensor_id, unit)
