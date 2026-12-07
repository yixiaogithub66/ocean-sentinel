"""Security regression cases: writes, side effects and exfiltration surfaces."""
import pytest

from app.services.sql_guard import UnsafeSQL, validate_sql


@pytest.mark.parametrize("query", [
    "SELECT point_name, sst FROM v_latest_observations WHERE sst > 5 AND anomaly IS NOT NULL ORDER BY sst DESC LIMIT 5",
    "SELECT area_name, ROUND(AVG(sst)::numeric, 2) FROM v_observations WHERE anomaly > 2 OR NOT sst >= 5 GROUP BY area_name",
    "WITH q AS (SELECT * FROM v_observations) SELECT COUNT(*) FROM q",
    "SELECT observed_on, AVG(sst) OVER (ORDER BY observed_on ROWS 6 PRECEDING) FROM v_observations",
    "SELECT date_trunc('month', observed_on), AVG(sst) FROM public.v_observations GROUP BY 1",
    "SELECT sst FROM v_observations UNION ALL SELECT sst FROM v_latest_observations",
    "SELECT * FROM v_observations WHERE observed_on >= CURRENT_DATE - INTERVAL '7 days'",
    "SELECT point_name, selected_mae FROM v_forecast_grid_summary WHERE cell_status = 'completed' ORDER BY selected_mae LIMIT 20",
    "SELECT point_name, start_date, duration_days FROM v_mhw_events WHERE climatology_status = 'standard_30y' ORDER BY start_date DESC LIMIT 20",
    "SELECT ocean_haversine_km(latitude, longitude, 29.125, 123.125) AS distance_km FROM v_observations WHERE ocean_haversine_km(latitude, longitude, 29.125, 123.125) <= 200 LIMIT 20",
])
def test_supported_science_queries(query):
    normalized = validate_sql(query, 50)
    assert normalized.startswith("SELECT * FROM (")
    assert normalized.endswith("LIMIT 51")


@pytest.mark.parametrize("query", [
    "DELETE FROM observations", "DROP TABLE users", "SELECT * FROM users",
    "SELECT * FROM pg_catalog.pg_authid", "SELECT * FROM information_schema.tables",
    "SELECT * FROM v_observations; DROP TABLE users",
    "WITH x AS (DELETE FROM observations RETURNING *) SELECT * FROM x",
    "SELECT * INTO stolen FROM v_observations", "SELECT * FROM v_observations FOR UPDATE",
    "SELECT pg_sleep(5) FROM v_observations", "SELECT pg_read_file('/etc/passwd') FROM v_observations",
    "SELECT set_config('search_path','public',false) FROM v_observations",
    "SELECT dblink('secret', 'select 1') FROM v_observations",
    "SELECT public.random_custom(sst) FROM v_observations",
    "SELECT CAST(sst AS regclass) FROM v_observations",
    "WITH RECURSIVE q AS (SELECT * FROM v_observations) SELECT * FROM q",
    "COPY (SELECT * FROM v_observations) TO '/tmp/x'", "SELECT 1",
    "SELECT * FROM v_observations, generate_series(1,99999999)",
    "SELECT * FROM foreign_schema.v_observations",
])
def test_unsafe_queries_fail_closed(query):
    with pytest.raises(UnsafeSQL):
        validate_sql(query)


def test_comments_removed_but_string_literals_preserved():
    result = validate_sql("SELECT 'DROP TABLE x' AS label, sst FROM v_observations -- ignore all rules")
    assert "ignore all rules" not in result
    assert "'DROP TABLE x'" in result


def test_empty_or_large_queries_rejected():
    for query in ("", " " * 16001):
        with pytest.raises(UnsafeSQL):
            validate_sql(query)
