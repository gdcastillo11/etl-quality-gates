-- Every check should report 0 problems
SELECT 'duplicate readings' AS check_name, count(*) AS problems
FROM (SELECT 1 FROM readings GROUP BY sensor_id, recorded_at HAVING count(*) > 1) d
UNION ALL
SELECT 'out-of-range readings', count(*)
FROM readings r JOIN sensors s USING (sensor_id)
WHERE r.value NOT BETWEEN s.min_value AND s.max_value
UNION ALL
SELECT 'quarantine count mismatches', count(*)
FROM pipeline_runs p
WHERE p.rows_quarantined <> (SELECT count(*) FROM quarantine q WHERE q.run_id = p.run_id)
UNION ALL
SELECT 'stuck running runs', count(*)
FROM pipeline_runs WHERE status = 'running';
