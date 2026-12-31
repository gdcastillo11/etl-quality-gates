
-- Core tables. Safe to re-run.
BEGIN;
 
CREATE TABLE IF NOT EXISTS sensors (
    sensor_id   text PRIMARY KEY,
    sensor_type text NOT NULL,
    unit        text NOT NULL,
    min_value   double precision NOT NULL,
    max_value   double precision NOT NULL,
    CHECK (min_value < max_value)
);
 
-- One row per unique file content
CREATE TABLE IF NOT EXISTS batches (
    batch_id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    file_name     text NOT NULL,
    source_sha256 text NOT NULL UNIQUE CHECK (source_sha256 ~ '^[0-9a-f]{64}$'),
    first_seen_at timestamptz NOT NULL DEFAULT now()
);
 
-- One row per attempt
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id         bigint NOT NULL REFERENCES batches,
    status           text NOT NULL DEFAULT 'running'
                     CHECK (status IN ('running', 'succeeded', 'failed', 'skipped')),
    rows_read        integer NOT NULL DEFAULT 0 CHECK (rows_read >= 0),
    rows_loaded      integer NOT NULL DEFAULT 0 CHECK (rows_loaded >= 0),
    rows_unchanged   integer NOT NULL DEFAULT 0 CHECK (rows_unchanged >= 0),
    rows_quarantined integer NOT NULL DEFAULT 0 CHECK (rows_quarantined >= 0),
    started_at       timestamptz NOT NULL DEFAULT now(),
    duration_ms      integer CHECK (duration_ms >= 0),
    error_message    text,
    -- Every row of a successful run must be accounted for
    CHECK (status <> 'succeeded'
           OR rows_read = rows_loaded + rows_unchanged + rows_quarantined)
);
 
-- A batch can succeed only once
CREATE UNIQUE INDEX IF NOT EXISTS one_success_per_batch
    ON pipeline_runs (batch_id) WHERE status = 'succeeded';
 
CREATE TABLE IF NOT EXISTS readings (
    sensor_id   text NOT NULL REFERENCES sensors,
    recorded_at timestamptz NOT NULL,
    -- Rejects NaN and +/-Infinity
    value       double precision NOT NULL
                CHECK (value > '-Infinity' AND value < 'Infinity'),
    batch_id    bigint NOT NULL REFERENCES batches,
    loaded_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (sensor_id, recorded_at)  -- upsert conflict target
);
 
CREATE TABLE IF NOT EXISTS quarantine (
    quarantine_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id         bigint NOT NULL REFERENCES pipeline_runs,
    row_number     integer NOT NULL CHECK (row_number > 0),
    reason_code    text NOT NULL CHECK (reason_code IN (
                       'MISSING_FIELD', 'BAD_TYPE', 'UNKNOWN_SENSOR',
                       'UNIT_MISMATCH', 'OUT_OF_RANGE', 'DUPLICATE_IN_BATCH')),
    raw_payload    jsonb NOT NULL,
    quarantined_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (run_id, row_number)
);
 
-- Synthetic sensors with made-up limits
INSERT INTO sensors (sensor_id, sensor_type, unit, min_value, max_value) VALUES
    ('PT-01', 'pressure',    'psi',    0, 1500),
    ('TC-01', 'temperature', 'degC', -50, 1200),
    ('LC-01', 'thrust',      'lbf',  -10, 2000)
ON CONFLICT (sensor_id) DO NOTHING;
 
COMMIT;