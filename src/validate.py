"""Quality gates: split raw rows into good readings and quarantined rows."""
import sys
from pathlib import Path

import psycopg

from src.db import connect
from src.ingest import parse_rows, read_batch
from src.transform import parse_timestamp, parse_value

FIELDS = ("sensor_id", "recorded_at", "value", "unit")


def load_sensors(conn: psycopg.Connection) -> dict:
    query = "SELECT sensor_id, unit, min_value, max_value FROM sensors"
    return {sid: (unit, low, high) for sid, unit, low, high in conn.execute(query)}


def check_row(row: dict, sensors: dict) -> tuple[str | None, dict | None]:
    """Return (reason_code, None) for a bad row, or (None, reading)."""
    text = {name: row[name].strip() for name in FIELDS}
    if not all(text.values()):
        return "MISSING_FIELD", None
    try:
        value = parse_value(text["value"])
        recorded_at = parse_timestamp(text["recorded_at"])
    except (ValueError, OverflowError):
        return "BAD_TYPE", None
    if text["sensor_id"] not in sensors:
        return "UNKNOWN_SENSOR", None
    unit, low, high = sensors[text["sensor_id"]]
    if text["unit"] != unit:
        return "UNIT_MISMATCH", None
    if not low <= value <= high:
        return "OUT_OF_RANGE", None
    return None, {"sensor_id": text["sensor_id"], "recorded_at": recorded_at, "value": value}


def validate(rows: list[dict], sensors: dict) -> tuple[list[dict], list[dict]]:
    good, bad, seen = [], [], set()
    for number, row in enumerate(rows, start=1):  # 1 = first row after header
        reason, reading = check_row(row, sensors)
        if reading:
            key = (reading["sensor_id"], reading["recorded_at"])
            if key in seen:  # first valid copy wins
                reason = "DUPLICATE_IN_BATCH"
            seen.add(key)
        if reason:
            bad.append({"row_number": number, "reason_code": reason, "raw_payload": row})
        else:
            good.append(reading)
    return good, bad


if __name__ == "__main__":  # read-only check: python -m src.validate FILE
    data, _ = read_batch(Path(sys.argv[1]))
    with connect() as conn:
        sensors = load_sensors(conn)
    good, bad = validate(parse_rows(data), sensors)
    print(f"good: {len(good)}, quarantined: {len(bad)}")
    for item in bad:
        print(f"  row {item['row_number']}: {item['reason_code']}")
