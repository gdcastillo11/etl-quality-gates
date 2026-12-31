import pytest

from src.load import run_file


def test_bad_rows_are_quarantined_and_good_rows_load(conn, bad_file):
    result = run_file(conn, bad_file)
    assert (result["loaded"], result["quarantined"]) == (1, 6)
    rows = conn.execute("SELECT reason_code FROM quarantine ORDER BY row_number")
    assert [code for (code,) in rows] == [
        "MISSING_FIELD", "BAD_TYPE", "UNKNOWN_SENSOR",
        "UNIT_MISMATCH", "OUT_OF_RANGE", "DUPLICATE_IN_BATCH",
    ]


def test_missing_column_fails_the_whole_file(conn, tmp_path):
    broken = tmp_path / "broken.csv"
    broken.write_text("sensor_id,value\nPT-01,5\n")
    with pytest.raises(ValueError, match="missing columns"):
        run_file(conn, broken)
    assert conn.execute("SELECT status FROM pipeline_runs").fetchone()[0] == "failed"
