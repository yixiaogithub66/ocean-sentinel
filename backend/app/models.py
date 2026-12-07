from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('admin','analyst','viewer')", name="valid_role"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(16), default="viewer", server_default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class SeaArea(Base):
    __tablename__ = "sea_areas"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    points: Mapped[list["MonitoringPoint"]] = relationship(back_populates="area")


class MonitoringPoint(Base):
    __tablename__ = "monitoring_points"
    __table_args__ = (
        CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude_range"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude_range"),
        CheckConstraint("kind IN ('analysis_cell','physical_station')", name="valid_kind"),
        UniqueConstraint("latitude", "longitude", "kind", name="uq_point_coordinates_kind"),
        Index("ix_monitoring_points_area_active", "area_id", "is_active"),
        Index("ix_monitoring_points_lat_lon", "latitude", "longitude"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    area_id: Mapped[int] = mapped_column(ForeignKey("sea_areas.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(120))
    code: Mapped[str] = mapped_column(String(64), unique=True)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    kind: Mapped[str] = mapped_column(String(32), default="analysis_cell", server_default="analysis_cell")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    area: Mapped[SeaArea] = relationship(back_populates="points")


class DataSource(Base):
    __tablename__ = "data_sources"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str] = mapped_column(String(64), unique=True)
    url: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    license: Mapped[str] = mapped_column(Text, default="Public domain / NOAA", server_default="Public domain / NOAA")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ImportRun(Base):
    __tablename__ = "import_runs"
    __table_args__ = (
        CheckConstraint("status IN ('pending','running','completed','failed')", name="valid_status"),
        CheckConstraint("end_date >= start_date", name="ordered_dates"),
        CheckConstraint("stride BETWEEN 1 AND 80", name="valid_stride"),
        CheckConstraint("records_imported >= 0 AND records_skipped >= 0", name="nonnegative_counts"),
        CheckConstraint("data_maturity IN ('preliminary','final')", name="valid_data_maturity"),
        Index("ix_import_runs_started_at", "started_at"),
        Index("ix_import_runs_job_id", "job_id"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.id", ondelete="RESTRICT"))
    job_id: Mapped[int | None] = mapped_column(ForeignKey("worker_jobs.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    bounds: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    stride: Mapped[int] = mapped_column(Integer, default=8, server_default="8")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    records_imported: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    records_skipped: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    data_maturity: Mapped[str] = mapped_column(String(16), default="final", server_default="final")
    error_message: Mapped[str | None] = mapped_column(Text)
    provenance: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")


class Observation(Base):
    __tablename__ = "observations"
    __table_args__ = (
        UniqueConstraint("point_id", "observed_on", "source_id", name="uq_observation_point_date_source"),
        CheckConstraint("sst BETWEEN -5 AND 45", name="plausible_sst"),
        CheckConstraint("anomaly IS NULL OR anomaly BETWEEN -25 AND 25", name="plausible_anomaly"),
        Index("ix_observations_date_point", "observed_on", "point_id"),
        Index("ix_observations_point_date", "point_id", "observed_on"),
        Index("ix_observations_source", "source_id"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("monitoring_points.id", ondelete="RESTRICT"))
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id", ondelete="RESTRICT"))
    import_run_id: Mapped[int | None] = mapped_column(ForeignKey("import_runs.id", ondelete="SET NULL"))
    observed_on: Mapped[date] = mapped_column(Date)
    sst: Mapped[float] = mapped_column(Float)
    anomaly: Mapped[float | None] = mapped_column(Float)
    quality_flag: Mapped[str] = mapped_column(String(64), default="provider_analysis", server_default="provider_analysis")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AlertRule(Base):
    __tablename__ = "alert_rules"
    __table_args__ = (
        CheckConstraint("metric IN ('sst','anomaly')", name="valid_metric"),
        CheckConstraint("operator IN ('>','>=','<','<=')", name="valid_operator"),
        CheckConstraint("severity IN ('info','warning','critical')", name="valid_severity"),
        UniqueConstraint("name", name="uq_alert_rule_name"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    metric: Mapped[str] = mapped_column(String(16))
    operator: Mapped[str] = mapped_column(String(2))
    threshold: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(16), default="warning", server_default="warning")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        UniqueConstraint("rule_id", "point_id", "observed_on", name="uq_alert_rule_point_date"),
        CheckConstraint("severity IN ('info','warning','critical')", name="valid_severity"),
        CheckConstraint("status IN ('active','acknowledged')", name="valid_status"),
        CheckConstraint("(status = 'active' AND acknowledged_at IS NULL AND acknowledged_by IS NULL) OR (status = 'acknowledged' AND acknowledged_at IS NOT NULL)", name="acknowledgement_consistent"),
        Index("ix_alerts_status_date", "status", "observed_on"),
        Index("ix_alerts_point_date", "point_id", "observed_on"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("monitoring_points.id", ondelete="RESTRICT"))
    rule_id: Mapped[int] = mapped_column(ForeignKey("alert_rules.id", ondelete="RESTRICT"))
    observation_id: Mapped[int | None] = mapped_column(ForeignKey("observations.id", ondelete="RESTRICT"))
    observed_on: Mapped[date] = mapped_column(Date)
    severity: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="active", server_default="active")
    message: Mapped[str] = mapped_column(Text)
    actual_value: Mapped[float] = mapped_column(Float)
    threshold: Mapped[float] = mapped_column(Float)
    acknowledged_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ForecastRun(Base):
    __tablename__ = "forecast_runs"
    __table_args__ = (
        CheckConstraint("status IN ('pending','running','completed','failed')", name="valid_status"),
        CheckConstraint("horizon BETWEEN 1 AND 3", name="valid_horizon"),
        UniqueConstraint(
            "eval_run_id",
            "point_id",
            name="uq_forecast_runs_eval_point",
        ),
        Index("ix_forecast_runs_point_created", "point_id", "created_at"),
        Index("ix_forecast_runs_job_id", "job_id"),
        Index("ix_forecast_runs_eval_run_id", "eval_run_id"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("monitoring_points.id", ondelete="RESTRICT"))
    job_id: Mapped[int | None] = mapped_column(ForeignKey("worker_jobs.id", ondelete="SET NULL"))
    eval_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("forecast_eval_runs.id", ondelete="CASCADE")
    )
    model_name: Mapped[str] = mapped_column(String(100), default="pending", server_default="pending")
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    trained_until: Mapped[date | None] = mapped_column(Date)
    horizon: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Forecast(Base):
    __tablename__ = "forecasts"
    __table_args__ = (
        UniqueConstraint("run_id", "target_date", name="uq_forecast_run_target"),
        UniqueConstraint("run_id", "horizon", name="uq_forecast_run_horizon"),
        CheckConstraint("horizon BETWEEN 1 AND 3", name="valid_horizon"),
        CheckConstraint("lower_bound IS NULL OR upper_bound IS NULL OR lower_bound <= upper_bound", name="ordered_interval"),
        Index("ix_forecasts_point_date", "point_id", "target_date"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("forecast_runs.id", ondelete="CASCADE"))
    point_id: Mapped[int] = mapped_column(ForeignKey("monitoring_points.id", ondelete="RESTRICT"))
    target_date: Mapped[date] = mapped_column(Date)
    horizon: Mapped[int] = mapped_column(Integer)
    predicted_sst: Mapped[float] = mapped_column(Float)
    lower_bound: Mapped[float | None] = mapped_column(Float)
    upper_bound: Mapped[float | None] = mapped_column(Float)


class ForecastEvalRun(Base):
    __tablename__ = "forecast_eval_runs"
    __table_args__ = (
        CheckConstraint("status IN ('pending','running','completed','failed')", name="valid_status"),
        CheckConstraint("horizon BETWEEN 1 AND 3", name="valid_horizon"),
        CheckConstraint(
            "requested_points >= 0 AND completed_points >= 0 AND failed_points >= 0",
            name="nonnegative_counts",
        ),
        CheckConstraint(
            "completed_points + failed_points <= requested_points",
            name="terminal_counts",
        ),
        Index("ix_forecast_eval_runs_job_id", "job_id"),
        Index("ix_forecast_eval_runs_status_created", "status", "created_at"),
        Index("ix_forecast_eval_runs_created_at", "created_at"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int | None] = mapped_column(
        ForeignKey("worker_jobs.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(
        String(16), default="pending", server_default="pending"
    )
    horizon: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
    requested_points: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )
    completed_points: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )
    failed_points: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    summary: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default="{}"
    )
    parameters: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default="{}"
    )
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ForecastCellMetric(Base):
    __tablename__ = "forecast_cell_metrics"
    __table_args__ = (
        CheckConstraint("status IN ('pending','running','completed','failed')", name="valid_status"),
        CheckConstraint("test_origin_count >= 0", name="nonnegative_origins"),
        UniqueConstraint(
            "eval_run_id",
            "point_id",
            name="uq_forecast_cell_metrics_run_point",
        ),
        Index("ix_forecast_cell_metrics_run_status", "eval_run_id", "status"),
        Index("ix_forecast_cell_metrics_point", "point_id"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    eval_run_id: Mapped[int] = mapped_column(
        ForeignKey("forecast_eval_runs.id", ondelete="CASCADE")
    )
    point_id: Mapped[int] = mapped_column(
        ForeignKey("monitoring_points.id", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(
        String(16), default="pending", server_default="pending"
    )
    selected_model: Mapped[str | None] = mapped_column(String(100))
    trained_until: Mapped[date | None] = mapped_column(Date)
    test_origin_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )
    selected_mae: Mapped[float | None] = mapped_column(Float)
    baseline_mae: Mapped[float | None] = mapped_column(Float)
    model_mae: Mapped[float | None] = mapped_column(Float)
    skill: Mapped[float | None] = mapped_column(Float)
    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default="{}"
    )
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ClimatologyBaseline(Base):
    __tablename__ = "climatology_baselines"
    __table_args__ = (
        CheckConstraint(
            "baseline_years BETWEEN 1 AND 100",
            name="valid_baseline_years",
        ),
        CheckConstraint(
            "point_count > 0 AND day_count BETWEEN 1 AND 366 AND row_count > 0",
            name="valid_shape",
        ),
        CheckConstraint(
            "row_count = point_count * day_count",
            name="row_count_matches_shape",
        ),
        CheckConstraint(
            "NOT is_standard_30y OR baseline_years >= 30",
            name="standard_requires_30y",
        ),
        Index("ix_climatology_baselines_imported", "imported_at"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(
        ForeignKey("data_sources.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(200))
    source_url: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    baseline_years: Mapped[int] = mapped_column(Integer)
    point_count: Mapped[int] = mapped_column(Integer)
    day_count: Mapped[int] = mapped_column(Integer)
    row_count: Mapped[int] = mapped_column(Integer)
    is_standard_30y: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    imported_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ClimatologyDailyStat(Base):
    __tablename__ = "climatology_daily_stats"
    __table_args__ = (
        UniqueConstraint(
            "baseline_id",
            "point_id",
            "day_of_year",
            name="uq_climatology_daily_stats_point_day",
        ),
        CheckConstraint("day_of_year BETWEEN 1 AND 366", name="valid_day_of_year"),
        CheckConstraint(
            "mean_sst BETWEEN -5 AND 45 AND p90_sst BETWEEN -5 AND 45",
            name="plausible_temperature",
        ),
        CheckConstraint("p90_sst >= mean_sst", name="ordered_percentile"),
        CheckConstraint(
            "baseline_years BETWEEN 1 AND 100",
            name="valid_baseline_years",
        ),
        Index("ix_climatology_daily_stats_point_day", "point_id", "day_of_year"),
        Index("ix_climatology_daily_stats_baseline", "baseline_id"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    baseline_id: Mapped[int] = mapped_column(
        ForeignKey("climatology_baselines.id", ondelete="CASCADE")
    )
    point_id: Mapped[int] = mapped_column(
        ForeignKey("monitoring_points.id", ondelete="RESTRICT")
    )
    day_of_year: Mapped[int] = mapped_column(Integer)
    mean_sst: Mapped[float] = mapped_column(Float)
    p90_sst: Mapped[float] = mapped_column(Float)
    baseline_years: Mapped[int] = mapped_column(Integer)


class MarineHeatwaveEvent(Base):
    __tablename__ = "mhw_events"
    __table_args__ = (
        UniqueConstraint(
            "baseline_id",
            "point_id",
            "start_date",
            name="uq_mhw_events_baseline_point_start",
        ),
        CheckConstraint("duration_days >= 5", name="minimum_duration"),
        CheckConstraint(
            "exceedance_days >= 5 AND exceedance_days <= duration_days",
            name="valid_exceedance_days",
        ),
        CheckConstraint("end_date >= start_date", name="ordered_dates"),
        CheckConstraint(
            "peak_date BETWEEN start_date AND end_date",
            name="peak_inside_event",
        ),
        Index("ix_mhw_events_point_start", "point_id", "start_date"),
        Index("ix_mhw_events_start", "start_date"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    baseline_id: Mapped[int] = mapped_column(
        ForeignKey("climatology_baselines.id", ondelete="CASCADE")
    )
    point_id: Mapped[int] = mapped_column(
        ForeignKey("monitoring_points.id", ondelete="RESTRICT")
    )
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    duration_days: Mapped[int] = mapped_column(Integer)
    exceedance_days: Mapped[int] = mapped_column(Integer)
    mean_intensity: Mapped[float] = mapped_column(Float)
    max_intensity: Mapped[float] = mapped_column(Float)
    cumulative_intensity: Mapped[float] = mapped_column(Float)
    peak_date: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class QueryLog(Base):
    __tablename__ = "query_logs"
    __table_args__ = (
        CheckConstraint("status IN ('success','error','blocked')", name="valid_status"),
        CheckConstraint("row_count >= 0 AND elapsed_ms >= 0", name="nonnegative_metrics"),
        Index("ix_query_logs_user_created", "user_id", "created_at"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    question: Mapped[str] = mapped_column(Text)
    sql: Mapped[str | None] = mapped_column(Text)
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(16))
    row_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    elapsed_ms: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_created_at", "created_at"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(80))
    entity_id: Mapped[str | None] = mapped_column(String(80))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class WorkerJob(Base):
    __tablename__ = "worker_jobs"
    __table_args__ = (
        CheckConstraint(
            "job_type IN ('import','incremental_sync','forecast','forecast_eval','climatology_import')",
            name="valid_job_type",
        ),
        CheckConstraint(
            "status IN ('queued','running','retrying','completed','failed')",
            name="valid_status",
        ),
        CheckConstraint(
            "attempt_count >= 0 AND max_attempts >= 1 AND attempt_count <= max_attempts",
            name="valid_attempts",
        ),
        UniqueConstraint("idempotency_key", name="uq_worker_jobs_idempotency_key"),
        Index(
            "ix_worker_jobs_claim",
            "status",
            "created_at",
            postgresql_where=text("status IN ('queued','running','retrying')"),
        ),
        Index(
            "uq_worker_jobs_active_import",
            "job_type",
            unique=True,
            postgresql_where=text(
                "job_type IN ('import','incremental_sync') "
                "AND status IN ('queued','running','retrying')"
            ),
        ),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    job_type: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="queued", server_default="queued")
    idempotency_key: Mapped[str] = mapped_column(String(200))
    lease_owner: Mapped[str | None] = mapped_column(String(200))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WorkerJobItem(Base):
    __tablename__ = "worker_job_items"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued','running','retrying','completed','failed')",
            name="valid_status",
        ),
        CheckConstraint(
            "attempt_count >= 0",
            name="nonnegative_attempts",
        ),
        UniqueConstraint("job_id", "item_key", name="uq_worker_job_items_job_key"),
        Index("ix_worker_job_items_job_status", "job_id", "status"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("worker_jobs.id", ondelete="CASCADE"))
    item_key: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(16), default="queued", server_default="queued")
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_message: Mapped[str | None] = mapped_column(Text)


class IngestionWatermark(Base):
    __tablename__ = "ingestion_watermarks"
    __table_args__ = (
        CheckConstraint(
            "latest_complete_date IS NULL OR latest_complete_date >= DATE '1981-09-01'",
            name="plausible_complete_date",
        ),
        Index("ix_ingestion_watermarks_source", "source_id", unique=True),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(
        ForeignKey("data_sources.id", ondelete="RESTRICT")
    )
    latest_complete_date: Mapped[date | None] = mapped_column(Date)
    last_attempted_date: Mapped[date | None] = mapped_column(Date)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    revision_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
