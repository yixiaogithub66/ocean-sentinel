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
        Index("ix_import_runs_started_at", "started_at"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    bounds: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    stride: Mapped[int] = mapped_column(Integer, default=8, server_default="8")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    records_imported: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    records_skipped: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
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
        Index("ix_forecast_runs_point_created", "point_id", "created_at"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("monitoring_points.id", ondelete="RESTRICT"))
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
