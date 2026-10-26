BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 4985e54cba1e

CREATE TABLE data_sources (
    id SERIAL NOT NULL, 
    name VARCHAR(200) NOT NULL, 
    code VARCHAR(64) NOT NULL, 
    url TEXT NOT NULL, 
    description TEXT DEFAULT '' NOT NULL, 
    license TEXT DEFAULT 'Public domain / NOAA' NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_data_sources PRIMARY KEY (id), 
    CONSTRAINT uq_data_sources_code UNIQUE (code)
);

CREATE TABLE sea_areas (
    id SERIAL NOT NULL, 
    name VARCHAR(100) NOT NULL, 
    code VARCHAR(32) NOT NULL, 
    description TEXT DEFAULT '' NOT NULL, 
    CONSTRAINT pk_sea_areas PRIMARY KEY (id), 
    CONSTRAINT uq_sea_areas_code UNIQUE (code), 
    CONSTRAINT uq_sea_areas_name UNIQUE (name)
);

CREATE TABLE users (
    id SERIAL NOT NULL, 
    username VARCHAR(64) NOT NULL, 
    password_hash VARCHAR(255) NOT NULL, 
    display_name VARCHAR(100) NOT NULL, 
    role VARCHAR(16) DEFAULT 'viewer' NOT NULL, 
    is_active BOOLEAN DEFAULT true NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_users PRIMARY KEY (id), 
    CONSTRAINT ck_users_valid_role CHECK (role IN ('admin','analyst','viewer')), 
    CONSTRAINT uq_users_username UNIQUE (username)
);

CREATE TABLE alert_rules (
    id SERIAL NOT NULL, 
    name VARCHAR(120) NOT NULL, 
    metric VARCHAR(16) NOT NULL, 
    operator VARCHAR(2) NOT NULL, 
    threshold FLOAT NOT NULL, 
    severity VARCHAR(16) DEFAULT 'warning' NOT NULL, 
    is_active BOOLEAN DEFAULT true NOT NULL, 
    created_by INTEGER, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_alert_rules PRIMARY KEY (id), 
    CONSTRAINT ck_alert_rules_valid_metric CHECK (metric IN ('sst','anomaly')), 
    CONSTRAINT ck_alert_rules_valid_operator CHECK (operator IN ('>','>=','<','<=')), 
    CONSTRAINT ck_alert_rules_valid_severity CHECK (severity IN ('info','warning','critical')), 
    CONSTRAINT fk_alert_rules_created_by_users FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE SET NULL, 
    CONSTRAINT uq_alert_rule_name UNIQUE (name)
);

CREATE TABLE audit_logs (
    id BIGSERIAL NOT NULL, 
    user_id INTEGER, 
    action VARCHAR(80) NOT NULL, 
    entity_type VARCHAR(80) NOT NULL, 
    entity_id VARCHAR(80), 
    details JSONB DEFAULT '{}' NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_audit_logs PRIMARY KEY (id), 
    CONSTRAINT fk_audit_logs_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

CREATE TABLE import_runs (
    id SERIAL NOT NULL, 
    source_id INTEGER, 
    status VARCHAR(16) DEFAULT 'pending' NOT NULL, 
    start_date DATE NOT NULL, 
    end_date DATE NOT NULL, 
    bounds JSONB DEFAULT '{}' NOT NULL, 
    stride INTEGER DEFAULT '8' NOT NULL, 
    started_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    finished_at TIMESTAMP WITH TIME ZONE, 
    records_imported INTEGER DEFAULT '0' NOT NULL, 
    records_skipped INTEGER DEFAULT '0' NOT NULL, 
    error_message TEXT, 
    provenance JSONB DEFAULT '{}' NOT NULL, 
    CONSTRAINT pk_import_runs PRIMARY KEY (id), 
    CONSTRAINT ck_import_runs_valid_status CHECK (status IN ('pending','running','completed','failed')), 
    CONSTRAINT ck_import_runs_ordered_dates CHECK (end_date >= start_date), 
    CONSTRAINT ck_import_runs_nonnegative_counts CHECK (records_imported >= 0 AND records_skipped >= 0), 
    CONSTRAINT ck_import_runs_valid_stride CHECK (stride BETWEEN 1 AND 80), 
    CONSTRAINT fk_import_runs_source_id_data_sources FOREIGN KEY(source_id) REFERENCES data_sources (id) ON DELETE RESTRICT
);

CREATE INDEX ix_import_runs_started_at ON import_runs (started_at);

CREATE TABLE monitoring_points (
    id SERIAL NOT NULL, 
    area_id INTEGER NOT NULL, 
    name VARCHAR(120) NOT NULL, 
    code VARCHAR(64) NOT NULL, 
    latitude FLOAT NOT NULL, 
    longitude FLOAT NOT NULL, 
    kind VARCHAR(32) DEFAULT 'analysis_cell' NOT NULL, 
    is_active BOOLEAN DEFAULT true NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_monitoring_points PRIMARY KEY (id), 
    CONSTRAINT ck_monitoring_points_valid_kind CHECK (kind IN ('analysis_cell','physical_station')), 
    CONSTRAINT ck_monitoring_points_latitude_range CHECK (latitude BETWEEN -90 AND 90), 
    CONSTRAINT ck_monitoring_points_longitude_range CHECK (longitude BETWEEN -180 AND 180), 
    CONSTRAINT fk_monitoring_points_area_id_sea_areas FOREIGN KEY(area_id) REFERENCES sea_areas (id) ON DELETE RESTRICT, 
    CONSTRAINT uq_monitoring_points_code UNIQUE (code), 
    CONSTRAINT uq_point_coordinates_kind UNIQUE (latitude, longitude, kind)
);

CREATE INDEX ix_monitoring_points_area_active ON monitoring_points (area_id, is_active);

CREATE INDEX ix_monitoring_points_lat_lon ON monitoring_points (latitude, longitude);

CREATE TABLE query_logs (
    id BIGSERIAL NOT NULL, 
    user_id INTEGER, 
    question TEXT NOT NULL, 
    sql TEXT, 
    provider VARCHAR(32) NOT NULL, 
    model VARCHAR(100), 
    status VARCHAR(16) NOT NULL, 
    row_count INTEGER DEFAULT '0' NOT NULL, 
    elapsed_ms FLOAT DEFAULT '0' NOT NULL, 
    error_message TEXT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_query_logs PRIMARY KEY (id), 
    CONSTRAINT ck_query_logs_valid_status CHECK (status IN ('success','error','blocked')), 
    CONSTRAINT ck_query_logs_nonnegative_metrics CHECK (row_count >= 0 AND elapsed_ms >= 0), 
    CONSTRAINT fk_query_logs_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_query_logs_user_created ON query_logs (user_id, created_at);

CREATE TABLE forecast_runs (
    id SERIAL NOT NULL, 
    point_id INTEGER NOT NULL, 
    model_name VARCHAR(100) DEFAULT 'pending' NOT NULL, 
    status VARCHAR(16) DEFAULT 'pending' NOT NULL, 
    trained_until DATE, 
    horizon INTEGER DEFAULT '3' NOT NULL, 
    metrics JSONB DEFAULT '{}' NOT NULL, 
    parameters JSONB DEFAULT '{}' NOT NULL, 
    error_message TEXT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    finished_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_forecast_runs PRIMARY KEY (id), 
    CONSTRAINT ck_forecast_runs_valid_status CHECK (status IN ('pending','running','completed','failed')), 
    CONSTRAINT ck_forecast_runs_valid_horizon CHECK (horizon BETWEEN 1 AND 3), 
    CONSTRAINT fk_forecast_runs_point_id_monitoring_points FOREIGN KEY(point_id) REFERENCES monitoring_points (id) ON DELETE RESTRICT
);

CREATE INDEX ix_forecast_runs_point_created ON forecast_runs (point_id, created_at);

CREATE TABLE observations (
    id BIGSERIAL NOT NULL, 
    point_id INTEGER NOT NULL, 
    source_id INTEGER NOT NULL, 
    import_run_id INTEGER, 
    observed_on DATE NOT NULL, 
    sst FLOAT NOT NULL, 
    anomaly FLOAT, 
    quality_flag VARCHAR(64) DEFAULT 'provider_analysis' NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_observations PRIMARY KEY (id), 
    CONSTRAINT ck_observations_plausible_anomaly CHECK (anomaly IS NULL OR anomaly BETWEEN -25 AND 25), 
    CONSTRAINT ck_observations_plausible_sst CHECK (sst BETWEEN -5 AND 45), 
    CONSTRAINT fk_observations_import_run_id_import_runs FOREIGN KEY(import_run_id) REFERENCES import_runs (id) ON DELETE SET NULL, 
    CONSTRAINT fk_observations_point_id_monitoring_points FOREIGN KEY(point_id) REFERENCES monitoring_points (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_observations_source_id_data_sources FOREIGN KEY(source_id) REFERENCES data_sources (id) ON DELETE RESTRICT, 
    CONSTRAINT uq_observation_point_date_source UNIQUE (point_id, observed_on, source_id)
);

CREATE INDEX ix_observations_date_point ON observations (observed_on, point_id);

CREATE INDEX ix_observations_point_date ON observations (point_id, observed_on);

CREATE INDEX ix_observations_source ON observations (source_id);

CREATE TABLE alerts (
    id BIGSERIAL NOT NULL, 
    point_id INTEGER NOT NULL, 
    rule_id INTEGER NOT NULL, 
    observation_id BIGINT, 
    observed_on DATE NOT NULL, 
    severity VARCHAR(16) NOT NULL, 
    status VARCHAR(16) DEFAULT 'active' NOT NULL, 
    message TEXT NOT NULL, 
    actual_value FLOAT NOT NULL, 
    threshold FLOAT NOT NULL, 
    acknowledged_by INTEGER, 
    acknowledged_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_alerts PRIMARY KEY (id), 
    CONSTRAINT ck_alerts_acknowledgement_consistent CHECK ((status = 'active' AND acknowledged_at IS NULL AND acknowledged_by IS NULL) OR (status = 'acknowledged' AND acknowledged_at IS NOT NULL)), 
    CONSTRAINT ck_alerts_valid_severity CHECK (severity IN ('info','warning','critical')), 
    CONSTRAINT ck_alerts_valid_status CHECK (status IN ('active','acknowledged')), 
    CONSTRAINT fk_alerts_acknowledged_by_users FOREIGN KEY(acknowledged_by) REFERENCES users (id) ON DELETE SET NULL, 
    CONSTRAINT fk_alerts_observation_id_observations FOREIGN KEY(observation_id) REFERENCES observations (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_alerts_point_id_monitoring_points FOREIGN KEY(point_id) REFERENCES monitoring_points (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_alerts_rule_id_alert_rules FOREIGN KEY(rule_id) REFERENCES alert_rules (id) ON DELETE RESTRICT, 
    CONSTRAINT uq_alert_rule_point_date UNIQUE (rule_id, point_id, observed_on)
);

CREATE INDEX ix_alerts_point_date ON alerts (point_id, observed_on);

CREATE INDEX ix_alerts_status_date ON alerts (status, observed_on);

CREATE TABLE forecasts (
    id BIGSERIAL NOT NULL, 
    run_id INTEGER NOT NULL, 
    point_id INTEGER NOT NULL, 
    target_date DATE NOT NULL, 
    horizon INTEGER NOT NULL, 
    predicted_sst FLOAT NOT NULL, 
    lower_bound FLOAT, 
    upper_bound FLOAT, 
    CONSTRAINT pk_forecasts PRIMARY KEY (id), 
    CONSTRAINT ck_forecasts_valid_horizon CHECK (horizon BETWEEN 1 AND 3), 
    CONSTRAINT ck_forecasts_ordered_interval CHECK (lower_bound IS NULL OR upper_bound IS NULL OR lower_bound <= upper_bound), 
    CONSTRAINT fk_forecasts_point_id_monitoring_points FOREIGN KEY(point_id) REFERENCES monitoring_points (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_forecasts_run_id_forecast_runs FOREIGN KEY(run_id) REFERENCES forecast_runs (id) ON DELETE CASCADE, 
    CONSTRAINT uq_forecast_run_horizon UNIQUE (run_id, horizon), 
    CONSTRAINT uq_forecast_run_target UNIQUE (run_id, target_date)
);

CREATE INDEX ix_forecasts_point_date ON forecasts (point_id, target_date);

INSERT INTO alembic_version (version_num) VALUES ('4985e54cba1e') RETURNING alembic_version.version_num;

-- Running upgrade 4985e54cba1e -> 8c71e90ca4bf

CREATE VIEW public.v_observations WITH (security_barrier=true) AS
        SELECT o.id, p.id AS point_id, p.name AS point_name, p.code AS point_code,
               p.latitude, p.longitude, p.kind AS point_kind,
               a.id AS area_id, a.name AS area_name, a.code AS area_code,
               o.observed_on, o.sst, o.anomaly, o.quality_flag,
               s.id AS source_id, s.name AS source_name
        FROM public.observations o
        JOIN public.monitoring_points p ON p.id=o.point_id
        JOIN public.sea_areas a ON a.id=p.area_id
        JOIN public.data_sources s ON s.id=o.source_id;

CREATE VIEW public.v_latest_observations WITH (security_barrier=true) AS
        SELECT DISTINCT ON (point_id) * FROM public.v_observations
        ORDER BY point_id,observed_on DESC,id DESC;

CREATE VIEW public.v_alerts WITH (security_barrier=true) AS
        SELECT x.id,p.id AS point_id,p.name AS point_name,a.id AS area_id,a.name AS area_name,
               r.name AS rule_name,r.metric,r.operator,x.observed_on,x.severity,x.status,
               x.message,x.actual_value,x.threshold,x.acknowledged_at
        FROM public.alerts x
        JOIN public.monitoring_points p ON p.id=x.point_id
        JOIN public.sea_areas a ON a.id=p.area_id
        JOIN public.alert_rules r ON r.id=x.rule_id;

CREATE VIEW public.v_forecasts WITH (security_barrier=true) AS
        SELECT r.id AS run_id,p.id AS point_id,p.name AS point_name,a.id AS area_id,a.name AS area_name,
               r.model_name,r.trained_until,r.created_at,
               f.target_date,f.horizon,f.predicted_sst,f.lower_bound,f.upper_bound
        FROM public.forecasts f
        JOIN public.forecast_runs r ON r.id=f.run_id
        JOIN public.monitoring_points p ON p.id=f.point_id
        JOIN public.sea_areas a ON a.id=p.area_id
        WHERE r.status='completed';

CREATE VIEW public.v_area_daily WITH (security_barrier=true) AS
        SELECT a.id AS area_id,a.name AS area_name,o.observed_on,
               count(DISTINCT p.id) AS point_count,avg(o.sst) AS mean_sst,
               avg(o.anomaly) AS mean_anomaly,min(o.sst) AS min_sst,max(o.sst) AS max_sst
        FROM public.observations o
        JOIN public.monitoring_points p ON p.id=o.point_id
        JOIN public.sea_areas a ON a.id=p.area_id
        GROUP BY a.id,a.name,o.observed_on;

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
        $$;

CREATE TRIGGER trg_historical_point_coordinates BEFORE UPDATE ON public.monitoring_points
        FOR EACH ROW EXECUTE FUNCTION public.enforce_historical_point_coordinates();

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
        $$;

CREATE TRIGGER trg_forecast_run_consistency BEFORE INSERT OR UPDATE ON public.forecasts
        FOR EACH ROW EXECUTE FUNCTION public.enforce_forecast_run_consistency();

UPDATE alembic_version SET version_num='8c71e90ca4bf' WHERE alembic_version.version_num = '4985e54cba1e';

-- Running upgrade 8c71e90ca4bf -> c10a760994ab

INSERT INTO sea_areas (code, name, description) VALUES ('bohai', '渤海邻域', '教学展示用经纬度分区：37°N以北、123°E以西；不是法定海域边界');

INSERT INTO sea_areas (code, name, description) VALUES ('yellow', '黄海邻域', '教学展示用经纬度分区：32°N以北其余网格；包含邻近外海，不是法定海域边界');

INSERT INTO sea_areas (code, name, description) VALUES ('east_china', '东海邻域', '教学展示用经纬度分区：23–32°N；包含邻近外海网格，不是法定海域边界');

INSERT INTO sea_areas (code, name, description) VALUES ('south_china', '南海邻域', '教学展示用经纬度分区：23°N以南；包含邻近外海网格，不是法定海域边界');

INSERT INTO data_sources (code, name, url, description, license) VALUES ('noaa-oisst-v2.1-final', 'NOAA OISST v2.1 日海温网格分析（最终版）', 'https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21Agg.csv', 'NOAA每日0.25° Level-4格点分析，融合卫星、船舶与浮标资料；网格不等同物理监测站。anomaly为提供方气候态差值。', 'NOAA public domain; cite NOAA OISST v2.1 and preserve provenance');

INSERT INTO alert_rules (name, metric, operator, threshold, severity, is_active) VALUES ('提供方暖异常 ≥ 2°C', 'anomaly', '>=', 2.0, 'warning', true);

INSERT INTO alert_rules (name, metric, operator, threshold, severity, is_active) VALUES ('提供方冷异常 ≤ -2°C', 'anomaly', '<=', -2.0, 'warning', true);

UPDATE alembic_version SET version_num='c10a760994ab' WHERE alembic_version.version_num = '8c71e90ca4bf';

COMMIT;

