# etl-quality-gates

Idempotent Python/PostgreSQL ETL pipeline for sensor telemetry, with SHA-256 deduplication, data quality gates, quarantine logging and pytest failure drills.

All data is synthetic: made-up sensors with made-up limits.

## What it guarantees

| Guarantee | How | Proof |
|---|---|---|
| Replaying a file changes nothing | SHA-256 check, plus a unique index allowing one success per batch | `tests/test_idempotency.py` |
| Bad rows do not stop a batch | Six quarantine reason codes | `tests/test_quarantine.py` |
| A failed load leaves no partial data | Rows and success status commit in one transaction | `tests/test_rollback.py` |

## Architecture

```mermaid
flowchart TD
    A[CSV batch] --> B[Compute SHA-256]
    B --> C{Already succeeded?}
    C -- yes --> D[Log run as skipped]
    C -- no --> E[Quality gates]
    E -- valid --> F[Upsert into readings]
    E -- invalid --> G[Insert into quarantine]
    F --> H[Commit and mark run succeeded]
    G --> H
```

## Setup (Ubuntu or WSL)

```bash
sudo apt update && sudo apt install -y git make postgresql python3-venv
sudo service postgresql start
sudo -u postgres createuser --createdb "$USER"

git clone https://github.com/gdcastillo11/etl-quality-gates.git
cd etl-quality-gates
createdb etl_quality_gates
createdb etl_quality_gates_test

python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
psql -d etl_quality_gates -v ON_ERROR_STOP=1 -f sql/01_schema.sql -f sql/02_indexes_and_views.sql
```

## Run

```bash
python -m src.load data/fixtures/telemetry_good.csv data/fixtures/telemetry_bad.csv data/fixtures/telemetry_good.csv
python -m src.report
```

On an empty database, the load prints:

```text
telemetry_good.csv: status=succeeded, read=6, loaded=6, unchanged=0, quarantined=0
telemetry_bad.csv: status=succeeded, read=7, loaded=1, unchanged=0, quarantined=6
telemetry_good.csv: status=skipped, read=0, loaded=0, unchanged=0, quarantined=0
```

See a [sample run report](docs/assets/run-summary.md).

## Test and check

```bash
pytest -v
psql -d etl_quality_gates -f sql/03_seed_checks.sql   # every check should show 0
```

Shortcuts: `make db`, `make run`, `make test`, `make report`.

## Index benchmark

A one-second time window across all sensors, on 600,000 synthetic rows (one local run):

| | Before index | After index |
|---|---|---|
| Plan | Parallel Seq Scan | Index Scan |
| Execution time | 32.153 ms | 1.758 ms |

To reproduce it, run the tests first (they create the test tables), then:

```bash
psql -P pager=off -d etl_quality_gates_test -f sql/benchmark.sql
```

## Design decisions

- The upsert updates a reading only when its value differs.
- The run record is committed before the load, so a rollback keeps evidence of the failure.
- Late readings are valid and load normally.

## Known limits

- A corrected file has a new hash, so the last file loaded wins for a repeated reading.
- Built for one load at a time; concurrent loads are not tested.
- Each file is read fully into memory.
