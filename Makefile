.PHONY: db run test report

db: ; psql -d etl_quality_gates -v ON_ERROR_STOP=1 -f sql/01_schema.sql -f sql/02_indexes_and_views.sql
run: ; python -m src.load data/fixtures/telemetry_good.csv data/fixtures/telemetry_bad.csv
test: ; pytest -v
report: ; python -m src.report
