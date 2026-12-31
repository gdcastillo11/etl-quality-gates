"""Read a batch file, fingerprint it, and check whether it was already loaded."""
import csv
import hashlib
import io
import sys
from pathlib import Path

import psycopg

from src.db import connect

REQUIRED_COLUMNS = {"sensor_id", "recorded_at", "value", "unit"}


def read_batch(path: Path) -> tuple[bytes, str]:
    # Read once so the hash and the rows come from the same bytes
    data = path.read_bytes()
    return data, hashlib.sha256(data).hexdigest()


def parse_rows(data: bytes) -> list[dict]:
    # utf-8-sig drops the invisible marker Excel adds to CSV files
    text = io.StringIO(data.decode("utf-8-sig"), newline="")
    reader = csv.DictReader(text, restkey="_extra", restval="")
    missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
    if missing:  # a bad header fails the whole file
        raise ValueError(f"missing columns: {', '.join(sorted(missing))}")
    return list(reader)


def already_loaded(conn: psycopg.Connection, sha256: str) -> bool:
    # Only a successful run counts, so failed files can be retried
    query = """
        SELECT EXISTS (
            SELECT 1 FROM batches b
            JOIN pipeline_runs r USING (batch_id)
            WHERE b.source_sha256 = %s AND r.status = 'succeeded')
    """
    return conn.execute(query, (sha256,)).fetchone()[0]


def register_batch(conn: psycopg.Connection, file_name: str, sha256: str) -> int:
    # Same content under a new name reuses the original batch
    conn.execute(
        "INSERT INTO batches (file_name, source_sha256) VALUES (%s, %s) "
        "ON CONFLICT (source_sha256) DO NOTHING",
        (file_name, sha256),
    )
    query = "SELECT batch_id FROM batches WHERE source_sha256 = %s"
    return conn.execute(query, (sha256,)).fetchone()[0]


if __name__ == "__main__":  # read-only check: python -m src.ingest FILE
    path = Path(sys.argv[1])
    data, sha256 = read_batch(path)
    rows = parse_rows(data)
    with connect() as conn:
        loaded = already_loaded(conn, sha256)
    print(f"{path.name}: {len(rows)} rows, hash {sha256[:12]}, already loaded: {loaded}")
