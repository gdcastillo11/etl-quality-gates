from src.load import run_file


def snapshot(conn):
    return conn.execute("SELECT * FROM readings ORDER BY sensor_id, recorded_at").fetchall()


def test_same_file_twice_changes_nothing(conn, good_file):
    assert run_file(conn, good_file)["loaded"] == 6
    before = snapshot(conn)
    assert run_file(conn, good_file)["status"] == "skipped"
    assert snapshot(conn) == before


def test_correction_updates_only_the_changed_row(conn, good_file, tmp_path):
    run_file(conn, good_file)
    corrected = tmp_path / "corrected.csv"
    corrected.write_text(good_file.read_text().replace("412.5", "413.0"))
    result = run_file(conn, corrected)
    assert (result["loaded"], result["unchanged"]) == (1, 5)
    assert len(snapshot(conn)) == 6  # updated in place, not duplicated
