"""Run one batch file through the pipeline and write the results."""
import sys
import time
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from src.config import ARCHIVE_DIR, INCOMING_DIR
from src.db import connect
from src.ingest import already_loaded, parse_rows, read_batch, register_batch
from src.validate import load_sensors, validate

# Affects 0 rows when the stored value is already identical
UPSERT = """
    INSERT INTO readings (sensor_id, recorded_at, value, batch_id)
    VALUES (%(sensor_id)s, %(recorded_at)s, %(value)s, %(batch_id)s)
    ON CONFLICT (sensor_id, recorded_at) DO UPDATE
        SET value = EXCLUDED.value, batch_id = EXCLUDED.batch_id, loaded_at = now()
        WHERE readings.value IS DISTINCT FROM EXCLUDED.value
"""


def write_rows(conn: psycopg.Connection, run_id: int, batch_id: int, good: list, bad: list) -> int:
    """Write both sets of rows and return how many readings changed."""
    loaded = 0
    with conn.cursor() as cur:
        if good:
            cur.executemany(UPSERT, [{**row, "batch_id": batch_id} for row in good])
            loaded = cur.rowcount
        cur.executemany(
            "INSERT INTO quarantine (run_id, row_number, reason_code, raw_payload) "
            "VALUES (%s, %s, %s, %s)",
            [(run_id, b["row_number"], b["reason_code"], Jsonb(b["raw_payload"])) for b in bad],
        )
    return loaded


def run_file(conn: psycopg.Connection, path: Path) -> dict:
    start = time.perf_counter()
    data, sha256 = read_batch(path)
    counts = {"read": 0, "loaded": 0, "unchanged": 0, "quarantined": 0}

    # Transaction 1: record the attempt so it survives a later rollback
    with conn.transaction():
        batch_id = register_batch(conn, path.name, sha256)
        status = "skipped" if already_loaded(conn, sha256) else "running"
        run_id = conn.execute(
            "INSERT INTO pipeline_runs (batch_id, status) VALUES (%s, %s) RETURNING run_id",
            (batch_id, status),
        ).fetchone()[0]

    if status == "running":
        try:
            rows = parse_rows(data)
            good, bad = validate(rows, load_sensors(conn))
            # Transaction 2: data and success status commit together, or not at all
            with conn.transaction():
                loaded = write_rows(conn, run_id, batch_id, good, bad)
                counts = {"read": len(rows), "loaded": loaded,
                          "unchanged": len(good) - loaded, "quarantined": len(bad)}
                conn.execute(
                    "UPDATE pipeline_runs SET status = 'succeeded', rows_read = %(read)s, "
                    "rows_loaded = %(loaded)s, rows_unchanged = %(unchanged)s, "
                    "rows_quarantined = %(quarantined)s, duration_ms = %(ms)s "
                    "WHERE run_id = %(run_id)s",
                    {**counts, "ms": int((time.perf_counter() - start) * 1000), "run_id": run_id},
                )
            status = "succeeded"
        except Exception as error:
            # Transaction 3: keep evidence of the failure
            with conn.transaction():
                conn.execute(
                    "UPDATE pipeline_runs SET status = 'failed', error_message = %s "
                    "WHERE run_id = %s",
                    (str(error), run_id),
                )
            raise

    # Only files dropped in data/incoming are moved, so fixtures stay put
    if path.resolve().parent == INCOMING_DIR:
        path.rename(ARCHIVE_DIR / f"{sha256[:12]}_{path.name}")
    return {"status": status, **counts}


if __name__ == "__main__":  # python -m src.load FILE [FILE ...]
    with connect() as conn:
        for name in sys.argv[1:]:
            result = run_file(conn, Path(name))
            print(f"{Path(name).name}: " + ", ".join(f"{k}={v}" for k, v in result.items()))
