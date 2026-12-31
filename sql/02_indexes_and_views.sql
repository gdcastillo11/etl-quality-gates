-- The primary key already covers "one sensor over time".
-- This index covers "all sensors in a time window".
CREATE INDEX IF NOT EXISTS readings_recorded_at_idx ON readings (recorded_at);

CREATE OR REPLACE VIEW batch_rejection_rate AS
SELECT b.batch_id, b.file_name, r.rows_read, r.rows_quarantined,
       round(100.0 * r.rows_quarantined / NULLIF(r.rows_read, 0), 1) AS rejection_pct
FROM pipeline_runs r
JOIN batches b USING (batch_id)
WHERE r.status = 'succeeded';

CREATE OR REPLACE VIEW quarantine_by_reason AS
SELECT reason_code, count(*) AS row_count
FROM quarantine
GROUP BY reason_code;

-- Average of the current and previous 4 readings per sensor
CREATE OR REPLACE VIEW sensor_rolling_average AS
SELECT sensor_id, recorded_at, value,
       avg(value) OVER (PARTITION BY sensor_id ORDER BY recorded_at
                        ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS rolling_avg_5
FROM readings;
