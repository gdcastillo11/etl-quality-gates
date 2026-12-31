import pytest

import src.load


def test_crash_mid_load_leaves_no_partial_data(conn, bad_file, monkeypatch):
    real_write = src.load.write_rows

    def write_then_crash(*args):
        real_write(*args)  # rows are written but not yet committed
        raise RuntimeError("simulated crash")

    monkeypatch.setattr(src.load, "write_rows", write_then_crash)
    with pytest.raises(RuntimeError):
        src.load.run_file(conn, bad_file)

    for table in ("readings", "quarantine"):
        assert conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
    run = conn.execute("SELECT status, error_message FROM pipeline_runs").fetchone()
    assert run == ("failed", "simulated crash")

    monkeypatch.undo()  # a retry of the same file must succeed
    assert src.load.run_file(conn, bad_file)["status"] == "succeeded"
