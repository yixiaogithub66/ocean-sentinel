"""Safe science views and immutable historical coordinates.

Revision ID: 8c71e90ca4bf
Revises: 4985e54cba1e
"""
from alembic import op

revision = "8c71e90ca4bf"
down_revision = "4985e54cba1e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE VIEW public.v_observations WITH (security_barrier=true) AS
        SELECT o.id, p.id AS point_id, p.name AS point_name, p.code AS point_code,
               p.latitude, p.longitude, p.kind AS point_kind,
               a.id AS area_id, a.name AS area_name, a.code AS area_code,
               o.observed_on, o.sst, o.anomaly, o.quality_flag,
               s.id AS source_id, s.name AS source_name
        FROM public.observations o
        JOIN public.monitoring_points p ON p.id=o.point_id
        JOIN public.sea_areas a ON a.id=p.area_id
        JOIN public.data_sources s ON s.id=o.source_id
    """)
    op.execute("""
        CREATE VIEW public.v_latest_observations WITH (security_barrier=true) AS
        SELECT DISTINCT ON (point_id) * FROM public.v_observations
        ORDER BY point_id,observed_on DESC,id DESC
    """)
    op.execute("""
        CREATE VIEW public.v_alerts WITH (security_barrier=true) AS
        SELECT x.id,p.id AS point_id,p.name AS point_name,a.id AS area_id,a.name AS area_name,
               r.name AS rule_name,r.metric,r.operator,x.observed_on,x.severity,x.status,
               x.message,x.actual_value,x.threshold,x.acknowledged_at
        FROM public.alerts x
        JOIN public.monitoring_points p ON p.id=x.point_id
        JOIN public.sea_areas a ON a.id=p.area_id
        JOIN public.alert_rules r ON r.id=x.rule_id
    """)
    op.execute("""
        CREATE VIEW public.v_forecasts WITH (security_barrier=true) AS
        SELECT r.id AS run_id,p.id AS point_id,p.name AS point_name,a.id AS area_id,a.name AS area_name,
               r.model_name,r.trained_until,r.created_at,
               f.target_date,f.horizon,f.predicted_sst,f.lower_bound,f.upper_bound
        FROM public.forecasts f
        JOIN public.forecast_runs r ON r.id=f.run_id
        JOIN public.monitoring_points p ON p.id=f.point_id
        JOIN public.sea_areas a ON a.id=p.area_id
        WHERE r.status='completed'
    """)
    op.execute("""
        CREATE VIEW public.v_area_daily WITH (security_barrier=true) AS
        SELECT a.id AS area_id,a.name AS area_name,o.observed_on,
               count(DISTINCT p.id) AS point_count,avg(o.sst) AS mean_sst,
               avg(o.anomaly) AS mean_anomaly,min(o.sst) AS min_sst,max(o.sst) AS max_sst
        FROM public.observations o
        JOIN public.monitoring_points p ON p.id=o.point_id
        JOIN public.sea_areas a ON a.id=p.area_id
        GROUP BY a.id,a.name,o.observed_on
    """)
    op.execute("""
        CREATE FUNCTION public.enforce_historical_point_coordinates() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
          IF (NEW.latitude,NEW.longitude,NEW.kind) IS DISTINCT FROM (OLD.latitude,OLD.longitude,OLD.kind)
             AND (EXISTS(SELECT 1 FROM public.observations WHERE point_id=OLD.id)
                  OR EXISTS(SELECT 1 FROM public.forecast_runs WHERE point_id=OLD.id)) THEN
            RAISE EXCEPTION 'Historical point coordinates and kind are immutable; create a new point'
              USING ERRCODE='23514';
          END IF;
          RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER trg_historical_point_coordinates BEFORE UPDATE ON public.monitoring_points
        FOR EACH ROW EXECUTE FUNCTION public.enforce_historical_point_coordinates()
    """)
    op.execute("""
        CREATE FUNCTION public.enforce_forecast_run_consistency() RETURNS trigger
        LANGUAGE plpgsql AS $$
        DECLARE r public.forecast_runs%ROWTYPE;
        BEGIN
          SELECT * INTO r FROM public.forecast_runs WHERE id=NEW.run_id;
          IF r.point_id IS DISTINCT FROM NEW.point_id OR r.trained_until IS NULL
             OR NEW.target_date <> r.trained_until + NEW.horizon THEN
            RAISE EXCEPTION 'Forecast point or target date is inconsistent with training run'
              USING ERRCODE='23514';
          END IF;
          RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER trg_forecast_run_consistency BEFORE INSERT OR UPDATE ON public.forecasts
        FOR EACH ROW EXECUTE FUNCTION public.enforce_forecast_run_consistency()
    """)
    # Reader grants are intentionally performed by credential bootstrap, after the dedicated login exists.


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_forecast_run_consistency ON public.forecasts")
    op.execute("DROP FUNCTION IF EXISTS public.enforce_forecast_run_consistency()")
    op.execute("DROP TRIGGER IF EXISTS trg_historical_point_coordinates ON public.monitoring_points")
    op.execute("DROP FUNCTION IF EXISTS public.enforce_historical_point_coordinates()")
    for name in ("v_area_daily", "v_forecasts", "v_alerts", "v_latest_observations", "v_observations"):
        op.execute(f"DROP VIEW IF EXISTS public.{name}")
