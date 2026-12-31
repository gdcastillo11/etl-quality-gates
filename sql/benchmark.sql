-- Use the TEST database. Everything here is rolled back.
\set ON_ERROR_STOP on
BEGIN;

-- 600,000 synthetic readings: 3 sensors, one every 10 ms
WITH b AS (
    INSERT INTO batches (file_name, source_sha256)
    VALUES ('benchmark', repeat('b', 64))
    RETURNING batch_id
)
INSERT INTO readings (sensor_id, recorded_at, value, batch_id)
SELECT s.sensor_id, timestamptz '2027-01-01 00:00+00' + n * interval '10 ms', 100, b.batch_id
FROM b, sensors s, generate_series(1, 200000) AS n;

\set query 'SELECT sensor_id, avg(value) FROM readings WHERE recorded_at >= ''2027-01-01 00:10:00+00'' AND recorded_at < ''2027-01-01 00:10:01+00'' GROUP BY sensor_id'

DROP INDEX IF EXISTS readings_recorded_at_idx;
ANALYZE readings;
\echo '===== BEFORE INDEX ====='
EXPLAIN ANALYZE :query;

CREATE INDEX readings_recorded_at_idx ON readings (recorded_at);
ANALYZE readings;
\echo '===== AFTER INDEX ====='
EXPLAIN ANALYZE :query;

ROLLBACK;
