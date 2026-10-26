-- All examples are read-only; date ranges refer to the actual dataset.
-- 1. Latest available analysis per sea-area neighbourhood.
SELECT area_name, observed_on, point_count, mean_sst, mean_anomaly
FROM v_area_daily
WHERE observed_on = (SELECT MAX(observed_on) FROM v_area_daily)
ORDER BY mean_sst DESC;

-- 2. Latest grid-cell temperature ranking with ties.
SELECT point_name, area_name, observed_on, sst,
       DENSE_RANK() OVER (PARTITION BY area_name ORDER BY sst DESC) AS area_rank
FROM v_latest_observations;

-- 3. Seven-day moving mean, grouped by cell.
SELECT point_id, observed_on, sst,
       AVG(sst) OVER (PARTITION BY point_id ORDER BY observed_on ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS moving_7_rows
FROM v_observations
WHERE point_id = 140 ORDER BY observed_on;

-- 4. Consecutive warm-anomaly islands (row-number gaps-and-islands).
WITH warm AS (
  SELECT point_id, observed_on,
         observed_on - (ROW_NUMBER() OVER (PARTITION BY point_id ORDER BY observed_on))::integer AS island
  FROM v_observations WHERE anomaly >= 2
)
SELECT point_id, MIN(observed_on) AS start_date, MAX(observed_on) AS end_date, COUNT(*) AS days
FROM warm GROUP BY point_id, island HAVING COUNT(*) >= 3 ORDER BY days DESC LIMIT 30;

-- 5. Source completeness and record coverage.
SELECT source_name, COUNT(*) AS records, COUNT(DISTINCT point_id) AS cells,
       MIN(observed_on) AS first_date, MAX(observed_on) AS last_date
FROM v_observations GROUP BY source_name;

-- 6. Conditional aggregates for latest anomaly composition.
SELECT area_name, COUNT(*) AS cells,
       COUNT(*) FILTER (WHERE anomaly >= 2) AS warm_cells,
       COUNT(*) FILTER (WHERE anomaly <= -2) AS cold_cells
FROM v_latest_observations GROUP BY area_name;

-- 7. Month-over-month mean SST difference.
WITH months AS (
  SELECT area_name, DATE_TRUNC('month', observed_on) AS month, AVG(sst) AS mean_sst
  FROM v_observations GROUP BY 1,2
)
SELECT *, mean_sst-LAG(mean_sst) OVER (PARTITION BY area_name ORDER BY month) AS delta
FROM months ORDER BY area_name, month;

-- 8. Date/space filtering over explicitly stored WGS84 coordinates.
SELECT point_name, latitude, longitude, sst, anomaly
FROM v_latest_observations
WHERE latitude BETWEEN 20 AND 30 AND longitude BETWEEN 115 AND 125
ORDER BY anomaly DESC;

-- 9. Alert lifecycle aggregation.
SELECT area_name, severity, status, COUNT(*) AS alerts
FROM v_alerts GROUP BY area_name,severity,status ORDER BY alerts DESC;

-- 10. Forecast provenance and interval width.
SELECT point_name, model_name, trained_until, target_date, horizon,
       predicted_sst, upper_bound-lower_bound AS interval_width
FROM v_forecasts ORDER BY run_id DESC,horizon;
