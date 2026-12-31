"""Shared fixtures. Tests use their own database, never your real one."""
import os

import pytest

from src.config import ROOT
from src.db import connect

TEST_URL = os.getenv("TEST_DATABASE_URL", "postgresql:///etl_quality_gates_test")


@pytest.fixture
def conn():
    with connect(TEST_URL) as connection:
        # Safety check before wiping tables
        assert connection.info.dbname.endswith("_test"), "not a test database"
        connection.execute((ROOT / "sql" / "01_schema.sql").read_text())
        connection.execute("TRUNCATE quarantine, readings, pipeline_runs, batches RESTART IDENTITY")
        yield connection


@pytest.fixture
def good_file():
    return ROOT / "data" / "fixtures" / "telemetry_good.csv"


@pytest.fixture
def bad_file():
    return ROOT / "data" / "fixtures" / "telemetry_bad.csv"
