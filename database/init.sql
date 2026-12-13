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

-- Running upgrade c10a760994ab -> a8d4c2e6f1b3

CREATE TABLE worker_jobs (
    id BIGSERIAL NOT NULL,
    job_type VARCHAR(32) NOT NULL,
    status VARCHAR(16) DEFAULT 'queued' NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    lease_owner VARCHAR(200),
    lease_expires_at TIMESTAMP WITH TIME ZONE,
    heartbeat_at TIMESTAMP WITH TIME ZONE,
    attempt_count INTEGER DEFAULT '0' NOT NULL,
    max_attempts INTEGER DEFAULT '3' NOT NULL,
    payload JSONB DEFAULT '{}'::jsonb NOT NULL,
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    finished_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT pk_worker_jobs PRIMARY KEY (id),
    CONSTRAINT ck_worker_jobs_ck_worker_jobs_valid_job_type CHECK (job_type IN ('import','forecast','forecast_eval','climatology_import')),
    CONSTRAINT ck_worker_jobs_ck_worker_jobs_valid_status CHECK (status IN ('queued','running','retrying','completed','failed')),
    CONSTRAINT ck_worker_jobs_ck_worker_jobs_valid_attempts CHECK (attempt_count >= 0 AND max_attempts >= 1 AND attempt_count <= max_attempts),
    CONSTRAINT uq_worker_jobs_idempotency_key UNIQUE (idempotency_key)
);

CREATE INDEX ix_worker_jobs_claim ON worker_jobs (status, created_at) WHERE status IN ('queued','running','retrying');

CREATE UNIQUE INDEX uq_worker_jobs_active_import ON worker_jobs (job_type) WHERE job_type = 'import' AND status IN ('queued','running','retrying');

CREATE TABLE worker_job_items (
    id BIGSERIAL NOT NULL,
    job_id BIGINT NOT NULL,
    item_key VARCHAR(200) NOT NULL,
    status VARCHAR(16) DEFAULT 'queued' NOT NULL,
    attempt_count INTEGER DEFAULT '0' NOT NULL,
    started_at TIMESTAMP WITH TIME ZONE,
    finished_at TIMESTAMP WITH TIME ZONE,
    error_message TEXT,
    CONSTRAINT pk_worker_job_items PRIMARY KEY (id),
    CONSTRAINT ck_worker_job_items_ck_worker_job_items_valid_status CHECK (status IN ('queued','running','retrying','completed','failed')),
    CONSTRAINT ck_worker_job_items_ck_worker_job_items_nonnegative_attempts CHECK (attempt_count >= 0),
    CONSTRAINT fk_worker_job_items_job_id_worker_jobs FOREIGN KEY(job_id) REFERENCES worker_jobs (id) ON DELETE CASCADE,
    CONSTRAINT uq_worker_job_items_job_key UNIQUE (job_id, item_key)
);

CREATE INDEX ix_worker_job_items_job_status ON worker_job_items (job_id, status);

ALTER TABLE import_runs ADD COLUMN job_id BIGINT;

ALTER TABLE import_runs ADD CONSTRAINT fk_import_runs_job_id_worker_jobs FOREIGN KEY(job_id) REFERENCES worker_jobs (id) ON DELETE SET NULL;

CREATE INDEX ix_import_runs_job_id ON import_runs (job_id);

ALTER TABLE forecast_runs ADD COLUMN job_id BIGINT;

ALTER TABLE forecast_runs ADD CONSTRAINT fk_forecast_runs_job_id_worker_jobs FOREIGN KEY(job_id) REFERENCES worker_jobs (id) ON DELETE SET NULL;

CREATE INDEX ix_forecast_runs_job_id ON forecast_runs (job_id);

UPDATE alembic_version SET version_num='a8d4c2e6f1b3' WHERE alembic_version.version_num = 'c10a760994ab';

-- Running upgrade a8d4c2e6f1b3 -> b9f1c3d4e2a7

ALTER TABLE import_runs ADD COLUMN data_maturity VARCHAR(16) DEFAULT 'final' NOT NULL;

ALTER TABLE import_runs ADD CONSTRAINT ck_import_runs_valid_data_maturity CHECK (data_maturity IN ('preliminary','final'));

CREATE TABLE ingestion_watermarks (
    id SERIAL NOT NULL,
    source_id INTEGER NOT NULL,
    latest_complete_date DATE,
    last_attempted_date DATE,
    last_success_at TIMESTAMP WITH TIME ZONE,
    last_error TEXT,
    revision_count INTEGER DEFAULT '0' NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_ingestion_watermarks PRIMARY KEY (id),
    CONSTRAINT ck_ingestion_watermarks_ck_ingestion_watermarks_plausib_df76 CHECK (latest_complete_date IS NULL OR latest_complete_date >= DATE '1981-09-01'),
    CONSTRAINT fk_ingestion_watermarks_source_id_data_sources FOREIGN KEY(source_id) REFERENCES data_sources (id) ON DELETE RESTRICT
);

CREATE UNIQUE INDEX ix_ingestion_watermarks_source ON ingestion_watermarks (source_id);

DO $$
        BEGIN
          IF EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conrelid = 'worker_jobs'::regclass
              AND conname = 'ck_worker_jobs_valid_job_type'
          ) THEN
            ALTER TABLE worker_jobs
              DROP CONSTRAINT ck_worker_jobs_valid_job_type;
          END IF;
          IF EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conrelid = 'worker_jobs'::regclass
              AND conname = 'ck_worker_jobs_ck_worker_jobs_valid_job_type'
          ) THEN
            ALTER TABLE worker_jobs
              DROP CONSTRAINT ck_worker_jobs_ck_worker_jobs_valid_job_type;
          END IF;
        END $$;;

ALTER TABLE worker_jobs ADD CONSTRAINT ck_worker_jobs_valid_job_type CHECK (job_type IN ('import','incremental_sync','forecast','forecast_eval','climatology_import'));

DROP INDEX uq_worker_jobs_active_import;

CREATE UNIQUE INDEX uq_worker_jobs_active_import ON worker_jobs (job_type) WHERE job_type IN ('import','incremental_sync') AND status IN ('queued','running','retrying');

INSERT INTO ingestion_watermarks (source_id)
        SELECT id FROM data_sources WHERE code = 'noaa-oisst-v2.1-final'
        ON CONFLICT (source_id) DO NOTHING;

UPDATE alembic_version SET version_num='b9f1c3d4e2a7' WHERE alembic_version.version_num = 'a8d4c2e6f1b3';

-- Running upgrade b9f1c3d4e2a7 -> c0a1b2c3d4e5

DO $$
        BEGIN
          IF EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conname = 'ck_import_runs_ck_import_runs_valid_data_maturity'
          ) THEN
            ALTER TABLE import_runs
              RENAME CONSTRAINT ck_import_runs_ck_import_runs_valid_data_maturity
              TO ck_import_runs_valid_data_maturity;
          END IF;
          IF EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conname = 'ck_worker_jobs_ck_worker_jobs_valid_job_type'
          ) THEN
            ALTER TABLE worker_jobs
              RENAME CONSTRAINT ck_worker_jobs_ck_worker_jobs_valid_job_type
              TO ck_worker_jobs_valid_job_type;
          END IF;
        END $$;;

UPDATE alembic_version SET version_num='c0a1b2c3d4e5' WHERE alembic_version.version_num = 'b9f1c3d4e2a7';

-- Running upgrade c0a1b2c3d4e5 -> d1a2b3c4e5f6

CREATE TABLE forecast_eval_runs (
    id SERIAL NOT NULL,
    job_id BIGINT,
    status VARCHAR(16) DEFAULT 'pending' NOT NULL,
    horizon INTEGER DEFAULT '3' NOT NULL,
    requested_points INTEGER DEFAULT '0' NOT NULL,
    completed_points INTEGER DEFAULT '0' NOT NULL,
    failed_points INTEGER DEFAULT '0' NOT NULL,
    summary JSONB DEFAULT '{}'::jsonb NOT NULL,
    parameters JSONB DEFAULT '{}'::jsonb NOT NULL,
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    finished_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT pk_forecast_eval_runs PRIMARY KEY (id),
    CONSTRAINT ck_forecast_eval_runs_valid_status CHECK (status IN ('pending','running','completed','failed')),
    CONSTRAINT ck_forecast_eval_runs_valid_horizon CHECK (horizon BETWEEN 1 AND 3),
    CONSTRAINT ck_forecast_eval_runs_nonnegative_counts CHECK (requested_points >= 0 AND completed_points >= 0 AND failed_points >= 0),
    CONSTRAINT fk_forecast_eval_runs_job_id_worker_jobs FOREIGN KEY(job_id) REFERENCES worker_jobs (id) ON DELETE SET NULL
);

CREATE INDEX ix_forecast_eval_runs_job_id ON forecast_eval_runs (job_id);

CREATE INDEX ix_forecast_eval_runs_status_created ON forecast_eval_runs (status, created_at);

CREATE TABLE forecast_cell_metrics (
    id BIGSERIAL NOT NULL,
    eval_run_id INTEGER NOT NULL,
    point_id INTEGER NOT NULL,
    status VARCHAR(16) DEFAULT 'pending' NOT NULL,
    selected_model VARCHAR(100),
    trained_until DATE,
    test_origin_count INTEGER DEFAULT '0' NOT NULL,
    selected_mae FLOAT,
    baseline_mae FLOAT,
    model_mae FLOAT,
    skill FLOAT,
    metrics JSONB DEFAULT '{}'::jsonb NOT NULL,
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_forecast_cell_metrics PRIMARY KEY (id),
    CONSTRAINT ck_forecast_cell_metrics_valid_status CHECK (status IN ('pending','running','completed','failed')),
    CONSTRAINT ck_forecast_cell_metrics_nonnegative_origins CHECK (test_origin_count >= 0),
    CONSTRAINT fk_forecast_cell_metrics_eval_run_id_forecast_eval_runs FOREIGN KEY(eval_run_id) REFERENCES forecast_eval_runs (id) ON DELETE CASCADE,
    CONSTRAINT fk_forecast_cell_metrics_point_id_monitoring_points FOREIGN KEY(point_id) REFERENCES monitoring_points (id) ON DELETE RESTRICT,
    CONSTRAINT uq_forecast_cell_metrics_run_point UNIQUE (eval_run_id, point_id)
);

CREATE INDEX ix_forecast_cell_metrics_run_status ON forecast_cell_metrics (eval_run_id, status);

CREATE INDEX ix_forecast_cell_metrics_point ON forecast_cell_metrics (point_id);

CREATE VIEW public.v_forecast_grid_summary WITH (security_barrier=true) AS
        SELECT e.id AS eval_run_id, p.id AS point_id, p.name AS point_name,
               p.code AS point_code, p.latitude, p.longitude,
               a.id AS area_id, a.name AS area_name,
               e.status AS run_status, e.horizon, e.created_at AS run_created_at,
               e.finished_at AS run_finished_at,
               m.status AS cell_status, m.selected_model, m.trained_until,
               m.test_origin_count, m.selected_mae, m.baseline_mae,
               m.model_mae, m.skill, m.metrics, m.error_message
        FROM public.forecast_cell_metrics m
        JOIN public.forecast_eval_runs e ON e.id = m.eval_run_id
        JOIN public.monitoring_points p ON p.id = m.point_id
        JOIN public.sea_areas a ON a.id = p.area_id;

UPDATE alembic_version SET version_num='d1a2b3c4e5f6' WHERE alembic_version.version_num = 'c0a1b2c3d4e5';

-- Running upgrade d1a2b3c4e5f6 -> e2b3c4d5f6a7

ALTER TABLE forecast_runs ADD COLUMN eval_run_id INTEGER;

UPDATE forecast_runs AS r
        SET eval_run_id = e.id
        FROM forecast_eval_runs AS e
        WHERE r.job_id = e.job_id;

ALTER TABLE forecast_runs ADD CONSTRAINT fk_forecast_runs_eval_run_id_forecast_eval_runs FOREIGN KEY(eval_run_id) REFERENCES forecast_eval_runs (id) ON DELETE CASCADE;

CREATE INDEX ix_forecast_runs_eval_run_id ON forecast_runs (eval_run_id);

ALTER TABLE forecast_runs ADD CONSTRAINT uq_forecast_runs_eval_point UNIQUE (eval_run_id, point_id);

CREATE INDEX ix_forecast_eval_runs_created_at ON forecast_eval_runs (created_at);

ALTER TABLE forecast_eval_runs ADD CONSTRAINT ck_forecast_eval_runs_ck_forecast_eval_runs_terminal_counts CHECK (completed_points + failed_points <= requested_points);

UPDATE alembic_version SET version_num='e2b3c4d5f6a7' WHERE alembic_version.version_num = 'd1a2b3c4e5f6';

-- Running upgrade e2b3c4d5f6a7 -> f3c4d5e6a7b8

CREATE TABLE climatology_baselines (
    id SERIAL NOT NULL,
    source_id INTEGER NOT NULL,
    name VARCHAR(200) NOT NULL,
    source_url TEXT NOT NULL,
    sha256 VARCHAR(64) NOT NULL,
    baseline_years INTEGER NOT NULL,
    point_count INTEGER NOT NULL,
    day_count INTEGER NOT NULL,
    row_count INTEGER NOT NULL,
    is_standard_30y BOOLEAN DEFAULT false NOT NULL,
    imported_by INTEGER,
    imported_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_climatology_baselines PRIMARY KEY (id),
    CONSTRAINT ck_climatology_baselines_valid_baseline_years CHECK (baseline_years BETWEEN 1 AND 100),
    CONSTRAINT ck_climatology_baselines_valid_shape CHECK (point_count > 0 AND day_count BETWEEN 1 AND 366 AND row_count > 0),
    CONSTRAINT ck_climatology_baselines_row_count_matches_shape CHECK (row_count = point_count * day_count),
    CONSTRAINT ck_climatology_baselines_standard_requires_30y CHECK (NOT is_standard_30y OR baseline_years >= 30),
    CONSTRAINT fk_climatology_baselines_source_id_data_sources FOREIGN KEY(source_id) REFERENCES data_sources (id) ON DELETE RESTRICT,
    CONSTRAINT fk_climatology_baselines_imported_by_users FOREIGN KEY(imported_by) REFERENCES users (id) ON DELETE SET NULL,
    CONSTRAINT uq_climatology_baselines_sha256 UNIQUE (sha256)
);

CREATE INDEX ix_climatology_baselines_imported ON climatology_baselines (imported_at);

CREATE TABLE climatology_daily_stats (
    id BIGSERIAL NOT NULL,
    baseline_id INTEGER NOT NULL,
    point_id INTEGER NOT NULL,
    day_of_year INTEGER NOT NULL,
    mean_sst FLOAT NOT NULL,
    p90_sst FLOAT NOT NULL,
    baseline_years INTEGER NOT NULL,
    CONSTRAINT pk_climatology_daily_stats PRIMARY KEY (id),
    CONSTRAINT ck_climatology_daily_stats_valid_day_of_year CHECK (day_of_year BETWEEN 1 AND 366),
    CONSTRAINT ck_climatology_daily_stats_plausible_temperature CHECK (mean_sst BETWEEN -5 AND 45 AND p90_sst BETWEEN -5 AND 45),
    CONSTRAINT ck_climatology_daily_stats_ordered_percentile CHECK (p90_sst >= mean_sst),
    CONSTRAINT ck_climatology_daily_stats_valid_baseline_years CHECK (baseline_years BETWEEN 1 AND 100),
    CONSTRAINT fk_climatology_daily_stats_baseline_id_climatology_baselines FOREIGN KEY(baseline_id) REFERENCES climatology_baselines (id) ON DELETE CASCADE,
    CONSTRAINT fk_climatology_daily_stats_point_id_monitoring_points FOREIGN KEY(point_id) REFERENCES monitoring_points (id) ON DELETE RESTRICT,
    CONSTRAINT uq_climatology_daily_stats_point_day UNIQUE (baseline_id, point_id, day_of_year)
);

CREATE INDEX ix_climatology_daily_stats_point_day ON climatology_daily_stats (point_id, day_of_year);

CREATE INDEX ix_climatology_daily_stats_baseline ON climatology_daily_stats (baseline_id);

CREATE TABLE mhw_events (
    id BIGSERIAL NOT NULL,
    baseline_id INTEGER NOT NULL,
    point_id INTEGER NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    duration_days INTEGER NOT NULL,
    exceedance_days INTEGER NOT NULL,
    mean_intensity FLOAT NOT NULL,
    max_intensity FLOAT NOT NULL,
    cumulative_intensity FLOAT NOT NULL,
    peak_date DATE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_mhw_events PRIMARY KEY (id),
    CONSTRAINT ck_mhw_events_minimum_duration CHECK (duration_days >= 5),
    CONSTRAINT ck_mhw_events_valid_exceedance_days CHECK (exceedance_days >= 5 AND exceedance_days <= duration_days),
    CONSTRAINT ck_mhw_events_ordered_dates CHECK (end_date >= start_date),
    CONSTRAINT ck_mhw_events_peak_inside_event CHECK (peak_date BETWEEN start_date AND end_date),
    CONSTRAINT fk_mhw_events_baseline_id_climatology_baselines FOREIGN KEY(baseline_id) REFERENCES climatology_baselines (id) ON DELETE CASCADE,
    CONSTRAINT fk_mhw_events_point_id_monitoring_points FOREIGN KEY(point_id) REFERENCES monitoring_points (id) ON DELETE RESTRICT,
    CONSTRAINT uq_mhw_events_baseline_point_start UNIQUE (baseline_id, point_id, start_date)
);

CREATE INDEX ix_mhw_events_point_start ON mhw_events (point_id, start_date);

CREATE INDEX ix_mhw_events_start ON mhw_events (start_date);

CREATE VIEW public.v_mhw_events WITH (security_barrier=true) AS
        SELECT e.id AS event_id, e.point_id, p.name AS point_name, p.code AS point_code,
               p.latitude, p.longitude, a.id AS area_id, a.name AS area_name,
               e.start_date, e.end_date, e.duration_days, e.exceedance_days,
               e.mean_intensity, e.max_intensity, e.cumulative_intensity, e.peak_date,
               e.baseline_id, b.baseline_years, b.sha256 AS baseline_sha256,
               'standard_30y' AS climatology_status,
               'Hobday event: SST > daily p90; >=5 exceedance days; <=2-day bridge' AS method,
               'NOAA gridded analysis cells; not physical stations' AS dataset_kind
        FROM public.mhw_events e
        JOIN public.climatology_baselines b ON b.id = e.baseline_id
        JOIN public.monitoring_points p ON p.id = e.point_id
        JOIN public.sea_areas a ON a.id = p.area_id
        WHERE b.is_standard_30y AND p.kind = 'analysis_cell';

UPDATE alembic_version SET version_num='f3c4d5e6a7b8' WHERE alembic_version.version_num = 'e2b3c4d5f6a7';

-- Running upgrade f3c4d5e6a7b8 -> g4d5e6f7a8b9

CREATE FUNCTION public.ocean_haversine_km(
            lat1 double precision,
            lon1 double precision,
            lat2 double precision,
            lon2 double precision
        ) RETURNS double precision
        LANGUAGE sql
        IMMUTABLE
        STRICT
        PARALLEL SAFE
        AS $$
            SELECT 2.0 * 6371.0088 * asin(
                least(
                    1.0::double precision,
                    sqrt(
                        power(sin(radians(lat2 - lat1) / 2.0), 2)
                        + cos(radians(lat1)) * cos(radians(lat2))
                        * power(sin(radians(lon2 - lon1) / 2.0), 2)
                    )
                )
            )
        $$;

DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ocean_app') THEN
                GRANT EXECUTE ON FUNCTION public.ocean_haversine_km(
                    double precision, double precision, double precision, double precision
                ) TO ocean_app;
            END IF;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ocean_reader') THEN
                GRANT EXECUTE ON FUNCTION public.ocean_haversine_km(
                    double precision, double precision, double precision, double precision
                ) TO ocean_reader;
            END IF;
        END
        $$;

UPDATE alembic_version SET version_num='g4d5e6f7a8b9' WHERE alembic_version.version_num = 'f3c4d5e6a7b8';

COMMIT;
