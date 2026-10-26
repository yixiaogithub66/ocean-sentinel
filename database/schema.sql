--
-- PostgreSQL database dump
--

-- Dumped from database version 17.5
-- Dumped by pg_dump version 17.5

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: enforce_forecast_run_consistency(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.enforce_forecast_run_consistency() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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


--
-- Name: enforce_historical_point_coordinates(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.enforce_historical_point_coordinates() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


--
-- Name: alert_rules; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alert_rules (
    id integer NOT NULL,
    name character varying(120) NOT NULL,
    metric character varying(16) NOT NULL,
    operator character varying(2) NOT NULL,
    threshold double precision NOT NULL,
    severity character varying(16) DEFAULT 'warning'::character varying NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_by integer,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_alert_rules_valid_metric CHECK (((metric)::text = ANY ((ARRAY['sst'::character varying, 'anomaly'::character varying])::text[]))),
    CONSTRAINT ck_alert_rules_valid_operator CHECK (((operator)::text = ANY ((ARRAY['>'::character varying, '>='::character varying, '<'::character varying, '<='::character varying])::text[]))),
    CONSTRAINT ck_alert_rules_valid_severity CHECK (((severity)::text = ANY ((ARRAY['info'::character varying, 'warning'::character varying, 'critical'::character varying])::text[])))
);


--
-- Name: alert_rules_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.alert_rules_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: alert_rules_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.alert_rules_id_seq OWNED BY public.alert_rules.id;


--
-- Name: alerts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alerts (
    id bigint NOT NULL,
    point_id integer NOT NULL,
    rule_id integer NOT NULL,
    observation_id bigint,
    observed_on date NOT NULL,
    severity character varying(16) NOT NULL,
    status character varying(16) DEFAULT 'active'::character varying NOT NULL,
    message text NOT NULL,
    actual_value double precision NOT NULL,
    threshold double precision NOT NULL,
    acknowledged_by integer,
    acknowledged_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_alerts_acknowledgement_consistent CHECK (((((status)::text = 'active'::text) AND (acknowledged_at IS NULL) AND (acknowledged_by IS NULL)) OR (((status)::text = 'acknowledged'::text) AND (acknowledged_at IS NOT NULL)))),
    CONSTRAINT ck_alerts_valid_severity CHECK (((severity)::text = ANY ((ARRAY['info'::character varying, 'warning'::character varying, 'critical'::character varying])::text[]))),
    CONSTRAINT ck_alerts_valid_status CHECK (((status)::text = ANY ((ARRAY['active'::character varying, 'acknowledged'::character varying])::text[])))
);


--
-- Name: alerts_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.alerts_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: alerts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.alerts_id_seq OWNED BY public.alerts.id;


--
-- Name: audit_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.audit_logs (
    id bigint NOT NULL,
    user_id integer,
    action character varying(80) NOT NULL,
    entity_type character varying(80) NOT NULL,
    entity_id character varying(80),
    details jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: audit_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.audit_logs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: audit_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.audit_logs_id_seq OWNED BY public.audit_logs.id;


--
-- Name: data_sources; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.data_sources (
    id integer NOT NULL,
    name character varying(200) NOT NULL,
    code character varying(64) NOT NULL,
    url text NOT NULL,
    description text DEFAULT ''::text NOT NULL,
    license text DEFAULT 'Public domain / NOAA'::text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: data_sources_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.data_sources_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: data_sources_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.data_sources_id_seq OWNED BY public.data_sources.id;


--
-- Name: forecast_runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.forecast_runs (
    id integer NOT NULL,
    point_id integer NOT NULL,
    model_name character varying(100) DEFAULT 'pending'::character varying NOT NULL,
    status character varying(16) DEFAULT 'pending'::character varying NOT NULL,
    trained_until date,
    horizon integer DEFAULT 3 NOT NULL,
    metrics jsonb DEFAULT '{}'::jsonb NOT NULL,
    parameters jsonb DEFAULT '{}'::jsonb NOT NULL,
    error_message text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    finished_at timestamp with time zone,
    CONSTRAINT ck_forecast_runs_valid_horizon CHECK (((horizon >= 1) AND (horizon <= 3))),
    CONSTRAINT ck_forecast_runs_valid_status CHECK (((status)::text = ANY ((ARRAY['pending'::character varying, 'running'::character varying, 'completed'::character varying, 'failed'::character varying])::text[])))
);


--
-- Name: forecast_runs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.forecast_runs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: forecast_runs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.forecast_runs_id_seq OWNED BY public.forecast_runs.id;


--
-- Name: forecasts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.forecasts (
    id bigint NOT NULL,
    run_id integer NOT NULL,
    point_id integer NOT NULL,
    target_date date NOT NULL,
    horizon integer NOT NULL,
    predicted_sst double precision NOT NULL,
    lower_bound double precision,
    upper_bound double precision,
    CONSTRAINT ck_forecasts_ordered_interval CHECK (((lower_bound IS NULL) OR (upper_bound IS NULL) OR (lower_bound <= upper_bound))),
    CONSTRAINT ck_forecasts_valid_horizon CHECK (((horizon >= 1) AND (horizon <= 3)))
);


--
-- Name: forecasts_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.forecasts_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: forecasts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.forecasts_id_seq OWNED BY public.forecasts.id;


--
-- Name: import_runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.import_runs (
    id integer NOT NULL,
    source_id integer,
    status character varying(16) DEFAULT 'pending'::character varying NOT NULL,
    start_date date NOT NULL,
    end_date date NOT NULL,
    bounds jsonb DEFAULT '{}'::jsonb NOT NULL,
    stride integer DEFAULT 8 NOT NULL,
    started_at timestamp with time zone DEFAULT now() NOT NULL,
    finished_at timestamp with time zone,
    records_imported integer DEFAULT 0 NOT NULL,
    records_skipped integer DEFAULT 0 NOT NULL,
    error_message text,
    provenance jsonb DEFAULT '{}'::jsonb NOT NULL,
    CONSTRAINT ck_import_runs_nonnegative_counts CHECK (((records_imported >= 0) AND (records_skipped >= 0))),
    CONSTRAINT ck_import_runs_ordered_dates CHECK ((end_date >= start_date)),
    CONSTRAINT ck_import_runs_valid_status CHECK (((status)::text = ANY ((ARRAY['pending'::character varying, 'running'::character varying, 'completed'::character varying, 'failed'::character varying])::text[]))),
    CONSTRAINT ck_import_runs_valid_stride CHECK (((stride >= 1) AND (stride <= 80)))
);


--
-- Name: import_runs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.import_runs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: import_runs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.import_runs_id_seq OWNED BY public.import_runs.id;


--
-- Name: monitoring_points; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.monitoring_points (
    id integer NOT NULL,
    area_id integer NOT NULL,
    name character varying(120) NOT NULL,
    code character varying(64) NOT NULL,
    latitude double precision NOT NULL,
    longitude double precision NOT NULL,
    kind character varying(32) DEFAULT 'analysis_cell'::character varying NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_monitoring_points_latitude_range CHECK (((latitude >= ('-90'::integer)::double precision) AND (latitude <= (90)::double precision))),
    CONSTRAINT ck_monitoring_points_longitude_range CHECK (((longitude >= ('-180'::integer)::double precision) AND (longitude <= (180)::double precision))),
    CONSTRAINT ck_monitoring_points_valid_kind CHECK (((kind)::text = ANY ((ARRAY['analysis_cell'::character varying, 'physical_station'::character varying])::text[])))
);


--
-- Name: monitoring_points_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.monitoring_points_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: monitoring_points_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.monitoring_points_id_seq OWNED BY public.monitoring_points.id;


--
-- Name: observations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.observations (
    id bigint NOT NULL,
    point_id integer NOT NULL,
    source_id integer NOT NULL,
    import_run_id integer,
    observed_on date NOT NULL,
    sst double precision NOT NULL,
    anomaly double precision,
    quality_flag character varying(64) DEFAULT 'provider_analysis'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_observations_plausible_anomaly CHECK (((anomaly IS NULL) OR ((anomaly >= ('-25'::integer)::double precision) AND (anomaly <= (25)::double precision)))),
    CONSTRAINT ck_observations_plausible_sst CHECK (((sst >= ('-5'::integer)::double precision) AND (sst <= (45)::double precision)))
);


--
-- Name: observations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.observations_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: observations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.observations_id_seq OWNED BY public.observations.id;


--
-- Name: query_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.query_logs (
    id bigint NOT NULL,
    user_id integer,
    question text NOT NULL,
    sql text,
    provider character varying(32) NOT NULL,
    model character varying(100),
    status character varying(16) NOT NULL,
    row_count integer DEFAULT 0 NOT NULL,
    elapsed_ms double precision DEFAULT '0'::double precision NOT NULL,
    error_message text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_query_logs_nonnegative_metrics CHECK (((row_count >= 0) AND (elapsed_ms >= (0)::double precision))),
    CONSTRAINT ck_query_logs_valid_status CHECK (((status)::text = ANY ((ARRAY['success'::character varying, 'error'::character varying, 'blocked'::character varying])::text[])))
);


--
-- Name: query_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.query_logs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: query_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.query_logs_id_seq OWNED BY public.query_logs.id;


--
-- Name: sea_areas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sea_areas (
    id integer NOT NULL,
    name character varying(100) NOT NULL,
    code character varying(32) NOT NULL,
    description text DEFAULT ''::text NOT NULL
);


--
-- Name: sea_areas_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.sea_areas_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: sea_areas_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.sea_areas_id_seq OWNED BY public.sea_areas.id;


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id integer NOT NULL,
    username character varying(64) NOT NULL,
    password_hash character varying(255) NOT NULL,
    display_name character varying(100) NOT NULL,
    role character varying(16) DEFAULT 'viewer'::character varying NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_users_valid_role CHECK (((role)::text = ANY ((ARRAY['admin'::character varying, 'analyst'::character varying, 'viewer'::character varying])::text[])))
);


--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.users_id_seq OWNED BY public.users.id;


--
-- Name: v_alerts; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_alerts WITH (security_barrier='true') AS
 SELECT x.id,
    p.id AS point_id,
    p.name AS point_name,
    a.id AS area_id,
    a.name AS area_name,
    r.name AS rule_name,
    r.metric,
    r.operator,
    x.observed_on,
    x.severity,
    x.status,
    x.message,
    x.actual_value,
    x.threshold,
    x.acknowledged_at
   FROM (((public.alerts x
     JOIN public.monitoring_points p ON ((p.id = x.point_id)))
     JOIN public.sea_areas a ON ((a.id = p.area_id)))
     JOIN public.alert_rules r ON ((r.id = x.rule_id)));


--
-- Name: v_area_daily; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_area_daily WITH (security_barrier='true') AS
 SELECT a.id AS area_id,
    a.name AS area_name,
    o.observed_on,
    count(DISTINCT p.id) AS point_count,
    avg(o.sst) AS mean_sst,
    avg(o.anomaly) AS mean_anomaly,
    min(o.sst) AS min_sst,
    max(o.sst) AS max_sst
   FROM ((public.observations o
     JOIN public.monitoring_points p ON ((p.id = o.point_id)))
     JOIN public.sea_areas a ON ((a.id = p.area_id)))
  GROUP BY a.id, a.name, o.observed_on;


--
-- Name: v_forecasts; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_forecasts WITH (security_barrier='true') AS
 SELECT r.id AS run_id,
    p.id AS point_id,
    p.name AS point_name,
    a.id AS area_id,
    a.name AS area_name,
    r.model_name,
    r.trained_until,
    r.created_at,
    f.target_date,
    f.horizon,
    f.predicted_sst,
    f.lower_bound,
    f.upper_bound
   FROM (((public.forecasts f
     JOIN public.forecast_runs r ON ((r.id = f.run_id)))
     JOIN public.monitoring_points p ON ((p.id = f.point_id)))
     JOIN public.sea_areas a ON ((a.id = p.area_id)))
  WHERE ((r.status)::text = 'completed'::text);


--
-- Name: v_observations; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_observations WITH (security_barrier='true') AS
 SELECT o.id,
    p.id AS point_id,
    p.name AS point_name,
    p.code AS point_code,
    p.latitude,
    p.longitude,
    p.kind AS point_kind,
    a.id AS area_id,
    a.name AS area_name,
    a.code AS area_code,
    o.observed_on,
    o.sst,
    o.anomaly,
    o.quality_flag,
    s.id AS source_id,
    s.name AS source_name
   FROM (((public.observations o
     JOIN public.monitoring_points p ON ((p.id = o.point_id)))
     JOIN public.sea_areas a ON ((a.id = p.area_id)))
     JOIN public.data_sources s ON ((s.id = o.source_id)));


--
-- Name: v_latest_observations; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_latest_observations WITH (security_barrier='true') AS
 SELECT DISTINCT ON (point_id) id,
    point_id,
    point_name,
    point_code,
    latitude,
    longitude,
    point_kind,
    area_id,
    area_name,
    area_code,
    observed_on,
    sst,
    anomaly,
    quality_flag,
    source_id,
    source_name
   FROM public.v_observations
  ORDER BY point_id, observed_on DESC, id DESC;


--
-- Name: alert_rules id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alert_rules ALTER COLUMN id SET DEFAULT nextval('public.alert_rules_id_seq'::regclass);


--
-- Name: alerts id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alerts ALTER COLUMN id SET DEFAULT nextval('public.alerts_id_seq'::regclass);


--
-- Name: audit_logs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs ALTER COLUMN id SET DEFAULT nextval('public.audit_logs_id_seq'::regclass);


--
-- Name: data_sources id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.data_sources ALTER COLUMN id SET DEFAULT nextval('public.data_sources_id_seq'::regclass);


--
-- Name: forecast_runs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.forecast_runs ALTER COLUMN id SET DEFAULT nextval('public.forecast_runs_id_seq'::regclass);


--
-- Name: forecasts id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.forecasts ALTER COLUMN id SET DEFAULT nextval('public.forecasts_id_seq'::regclass);


--
-- Name: import_runs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.import_runs ALTER COLUMN id SET DEFAULT nextval('public.import_runs_id_seq'::regclass);


--
-- Name: monitoring_points id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.monitoring_points ALTER COLUMN id SET DEFAULT nextval('public.monitoring_points_id_seq'::regclass);


--
-- Name: observations id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.observations ALTER COLUMN id SET DEFAULT nextval('public.observations_id_seq'::regclass);


--
-- Name: query_logs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.query_logs ALTER COLUMN id SET DEFAULT nextval('public.query_logs_id_seq'::regclass);


--
-- Name: sea_areas id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sea_areas ALTER COLUMN id SET DEFAULT nextval('public.sea_areas_id_seq'::regclass);


--
-- Name: users id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: alert_rules pk_alert_rules; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alert_rules
    ADD CONSTRAINT pk_alert_rules PRIMARY KEY (id);


--
-- Name: alerts pk_alerts; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alerts
    ADD CONSTRAINT pk_alerts PRIMARY KEY (id);


--
-- Name: audit_logs pk_audit_logs; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT pk_audit_logs PRIMARY KEY (id);


--
-- Name: data_sources pk_data_sources; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.data_sources
    ADD CONSTRAINT pk_data_sources PRIMARY KEY (id);


--
-- Name: forecast_runs pk_forecast_runs; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.forecast_runs
    ADD CONSTRAINT pk_forecast_runs PRIMARY KEY (id);


--
-- Name: forecasts pk_forecasts; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.forecasts
    ADD CONSTRAINT pk_forecasts PRIMARY KEY (id);


--
-- Name: import_runs pk_import_runs; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.import_runs
    ADD CONSTRAINT pk_import_runs PRIMARY KEY (id);


--
-- Name: monitoring_points pk_monitoring_points; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.monitoring_points
    ADD CONSTRAINT pk_monitoring_points PRIMARY KEY (id);


--
-- Name: observations pk_observations; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.observations
    ADD CONSTRAINT pk_observations PRIMARY KEY (id);


--
-- Name: query_logs pk_query_logs; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.query_logs
    ADD CONSTRAINT pk_query_logs PRIMARY KEY (id);


--
-- Name: sea_areas pk_sea_areas; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sea_areas
    ADD CONSTRAINT pk_sea_areas PRIMARY KEY (id);


--
-- Name: users pk_users; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT pk_users PRIMARY KEY (id);


--
-- Name: alert_rules uq_alert_rule_name; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alert_rules
    ADD CONSTRAINT uq_alert_rule_name UNIQUE (name);


--
-- Name: alerts uq_alert_rule_point_date; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alerts
    ADD CONSTRAINT uq_alert_rule_point_date UNIQUE (rule_id, point_id, observed_on);


--
-- Name: data_sources uq_data_sources_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.data_sources
    ADD CONSTRAINT uq_data_sources_code UNIQUE (code);


--
-- Name: forecasts uq_forecast_run_horizon; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.forecasts
    ADD CONSTRAINT uq_forecast_run_horizon UNIQUE (run_id, horizon);


--
-- Name: forecasts uq_forecast_run_target; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.forecasts
    ADD CONSTRAINT uq_forecast_run_target UNIQUE (run_id, target_date);


--
-- Name: monitoring_points uq_monitoring_points_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.monitoring_points
    ADD CONSTRAINT uq_monitoring_points_code UNIQUE (code);


--
-- Name: observations uq_observation_point_date_source; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.observations
    ADD CONSTRAINT uq_observation_point_date_source UNIQUE (point_id, observed_on, source_id);


--
-- Name: monitoring_points uq_point_coordinates_kind; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.monitoring_points
    ADD CONSTRAINT uq_point_coordinates_kind UNIQUE (latitude, longitude, kind);


--
-- Name: sea_areas uq_sea_areas_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sea_areas
    ADD CONSTRAINT uq_sea_areas_code UNIQUE (code);


--
-- Name: sea_areas uq_sea_areas_name; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sea_areas
    ADD CONSTRAINT uq_sea_areas_name UNIQUE (name);


--
-- Name: users uq_users_username; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT uq_users_username UNIQUE (username);


--
-- Name: ix_alerts_point_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_alerts_point_date ON public.alerts USING btree (point_id, observed_on);


--
-- Name: ix_alerts_status_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_alerts_status_date ON public.alerts USING btree (status, observed_on);


--
-- Name: ix_audit_logs_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_audit_logs_created_at ON public.audit_logs USING btree (created_at);


--
-- Name: ix_forecast_runs_point_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_forecast_runs_point_created ON public.forecast_runs USING btree (point_id, created_at);


--
-- Name: ix_forecasts_point_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_forecasts_point_date ON public.forecasts USING btree (point_id, target_date);


--
-- Name: ix_import_runs_started_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_import_runs_started_at ON public.import_runs USING btree (started_at);


--
-- Name: ix_monitoring_points_area_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_monitoring_points_area_active ON public.monitoring_points USING btree (area_id, is_active);


--
-- Name: ix_monitoring_points_lat_lon; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_monitoring_points_lat_lon ON public.monitoring_points USING btree (latitude, longitude);


--
-- Name: ix_observations_date_point; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_observations_date_point ON public.observations USING btree (observed_on, point_id);


--
-- Name: ix_observations_point_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_observations_point_date ON public.observations USING btree (point_id, observed_on);


--
-- Name: ix_observations_source; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_observations_source ON public.observations USING btree (source_id);


--
-- Name: ix_query_logs_user_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_query_logs_user_created ON public.query_logs USING btree (user_id, created_at);


--
-- Name: forecasts trg_forecast_run_consistency; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_forecast_run_consistency BEFORE INSERT OR UPDATE ON public.forecasts FOR EACH ROW EXECUTE FUNCTION public.enforce_forecast_run_consistency();


--
-- Name: monitoring_points trg_historical_point_coordinates; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_historical_point_coordinates BEFORE UPDATE ON public.monitoring_points FOR EACH ROW EXECUTE FUNCTION public.enforce_historical_point_coordinates();


--
-- Name: alert_rules fk_alert_rules_created_by_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alert_rules
    ADD CONSTRAINT fk_alert_rules_created_by_users FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: alerts fk_alerts_acknowledged_by_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alerts
    ADD CONSTRAINT fk_alerts_acknowledged_by_users FOREIGN KEY (acknowledged_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: alerts fk_alerts_observation_id_observations; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alerts
    ADD CONSTRAINT fk_alerts_observation_id_observations FOREIGN KEY (observation_id) REFERENCES public.observations(id) ON DELETE RESTRICT;


--
-- Name: alerts fk_alerts_point_id_monitoring_points; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alerts
    ADD CONSTRAINT fk_alerts_point_id_monitoring_points FOREIGN KEY (point_id) REFERENCES public.monitoring_points(id) ON DELETE RESTRICT;


--
-- Name: alerts fk_alerts_rule_id_alert_rules; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alerts
    ADD CONSTRAINT fk_alerts_rule_id_alert_rules FOREIGN KEY (rule_id) REFERENCES public.alert_rules(id) ON DELETE RESTRICT;


--
-- Name: audit_logs fk_audit_logs_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT fk_audit_logs_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: forecast_runs fk_forecast_runs_point_id_monitoring_points; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.forecast_runs
    ADD CONSTRAINT fk_forecast_runs_point_id_monitoring_points FOREIGN KEY (point_id) REFERENCES public.monitoring_points(id) ON DELETE RESTRICT;


--
-- Name: forecasts fk_forecasts_point_id_monitoring_points; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.forecasts
    ADD CONSTRAINT fk_forecasts_point_id_monitoring_points FOREIGN KEY (point_id) REFERENCES public.monitoring_points(id) ON DELETE RESTRICT;


--
-- Name: forecasts fk_forecasts_run_id_forecast_runs; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.forecasts
    ADD CONSTRAINT fk_forecasts_run_id_forecast_runs FOREIGN KEY (run_id) REFERENCES public.forecast_runs(id) ON DELETE CASCADE;


--
-- Name: import_runs fk_import_runs_source_id_data_sources; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.import_runs
    ADD CONSTRAINT fk_import_runs_source_id_data_sources FOREIGN KEY (source_id) REFERENCES public.data_sources(id) ON DELETE RESTRICT;


--
-- Name: monitoring_points fk_monitoring_points_area_id_sea_areas; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.monitoring_points
    ADD CONSTRAINT fk_monitoring_points_area_id_sea_areas FOREIGN KEY (area_id) REFERENCES public.sea_areas(id) ON DELETE RESTRICT;


--
-- Name: observations fk_observations_import_run_id_import_runs; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.observations
    ADD CONSTRAINT fk_observations_import_run_id_import_runs FOREIGN KEY (import_run_id) REFERENCES public.import_runs(id) ON DELETE SET NULL;


--
-- Name: observations fk_observations_point_id_monitoring_points; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.observations
    ADD CONSTRAINT fk_observations_point_id_monitoring_points FOREIGN KEY (point_id) REFERENCES public.monitoring_points(id) ON DELETE RESTRICT;


--
-- Name: observations fk_observations_source_id_data_sources; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.observations
    ADD CONSTRAINT fk_observations_source_id_data_sources FOREIGN KEY (source_id) REFERENCES public.data_sources(id) ON DELETE RESTRICT;


--
-- Name: query_logs fk_query_logs_user_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.query_logs
    ADD CONSTRAINT fk_query_logs_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- PostgreSQL database dump complete
--

