"""Climatology baselines, daily statistics, MHW events and reader view.

Revision ID: f3c4d5e6a7b8
Revises: e2b3c4d5f6a7
"""

import sqlalchemy as sa

from alembic import op

revision = "f3c4d5e6a7b8"
down_revision = "e2b3c4d5f6a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "climatology_baselines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("baseline_years", sa.Integer(), nullable=False),
        sa.Column("point_count", sa.Integer(), nullable=False),
        sa.Column("day_count", sa.Integer(), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column(
            "is_standard_30y",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("imported_by", sa.Integer(), nullable=True),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "baseline_years BETWEEN 1 AND 100",
            name="valid_baseline_years",
        ),
        sa.CheckConstraint(
            "point_count > 0 AND day_count BETWEEN 1 AND 366 AND row_count > 0",
            name="valid_shape",
        ),
        sa.CheckConstraint(
            "row_count = point_count * day_count",
            name="row_count_matches_shape",
        ),
        sa.CheckConstraint(
            "NOT is_standard_30y OR baseline_years >= 30",
            name="standard_requires_30y",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name="fk_climatology_baselines_source_id_data_sources",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["imported_by"],
            ["users.id"],
            name="fk_climatology_baselines_imported_by_users",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint("sha256", name="uq_climatology_baselines_sha256"),
    )
    op.create_index(
        "ix_climatology_baselines_imported",
        "climatology_baselines",
        ["imported_at"],
    )
    op.create_table(
        "climatology_daily_stats",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("baseline_id", sa.Integer(), nullable=False),
        sa.Column("point_id", sa.Integer(), nullable=False),
        sa.Column("day_of_year", sa.Integer(), nullable=False),
        sa.Column("mean_sst", sa.Float(), nullable=False),
        sa.Column("p90_sst", sa.Float(), nullable=False),
        sa.Column("baseline_years", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "day_of_year BETWEEN 1 AND 366",
            name="valid_day_of_year",
        ),
        sa.CheckConstraint(
            "mean_sst BETWEEN -5 AND 45 AND p90_sst BETWEEN -5 AND 45",
            name="plausible_temperature",
        ),
        sa.CheckConstraint("p90_sst >= mean_sst", name="ordered_percentile"),
        sa.CheckConstraint(
            "baseline_years BETWEEN 1 AND 100",
            name="valid_baseline_years",
        ),
        sa.ForeignKeyConstraint(
            ["baseline_id"],
            ["climatology_baselines.id"],
            name="fk_climatology_daily_stats_baseline_id_climatology_baselines",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["point_id"],
            ["monitoring_points.id"],
            name="fk_climatology_daily_stats_point_id_monitoring_points",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "baseline_id",
            "point_id",
            "day_of_year",
            name="uq_climatology_daily_stats_point_day",
        ),
    )
    op.create_index(
        "ix_climatology_daily_stats_point_day",
        "climatology_daily_stats",
        ["point_id", "day_of_year"],
    )
    op.create_index(
        "ix_climatology_daily_stats_baseline",
        "climatology_daily_stats",
        ["baseline_id"],
    )
    op.create_table(
        "mhw_events",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("baseline_id", sa.Integer(), nullable=False),
        sa.Column("point_id", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False),
        sa.Column("exceedance_days", sa.Integer(), nullable=False),
        sa.Column("mean_intensity", sa.Float(), nullable=False),
        sa.Column("max_intensity", sa.Float(), nullable=False),
        sa.Column("cumulative_intensity", sa.Float(), nullable=False),
        sa.Column("peak_date", sa.Date(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("duration_days >= 5", name="minimum_duration"),
        sa.CheckConstraint(
            "exceedance_days >= 5 AND exceedance_days <= duration_days",
            name="valid_exceedance_days",
        ),
        sa.CheckConstraint("end_date >= start_date", name="ordered_dates"),
        sa.CheckConstraint(
            "peak_date BETWEEN start_date AND end_date",
            name="peak_inside_event",
        ),
        sa.ForeignKeyConstraint(
            ["baseline_id"],
            ["climatology_baselines.id"],
            name="fk_mhw_events_baseline_id_climatology_baselines",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["point_id"],
            ["monitoring_points.id"],
            name="fk_mhw_events_point_id_monitoring_points",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "baseline_id",
            "point_id",
            "start_date",
            name="uq_mhw_events_baseline_point_start",
        ),
    )
    op.create_index(
        "ix_mhw_events_point_start",
        "mhw_events",
        ["point_id", "start_date"],
    )
    op.create_index("ix_mhw_events_start", "mhw_events", ["start_date"])
    op.execute(
        """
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
        WHERE b.is_standard_30y AND p.kind = 'analysis_cell'
        """
    )


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS public.v_mhw_events")
    op.drop_index("ix_mhw_events_start", table_name="mhw_events")
    op.drop_index("ix_mhw_events_point_start", table_name="mhw_events")
    op.drop_table("mhw_events")
    op.drop_index(
        "ix_climatology_daily_stats_baseline",
        table_name="climatology_daily_stats",
    )
    op.drop_index(
        "ix_climatology_daily_stats_point_day",
        table_name="climatology_daily_stats",
    )
    op.drop_table("climatology_daily_stats")
    op.drop_index(
        "ix_climatology_baselines_imported",
        table_name="climatology_baselines",
    )
    op.drop_table("climatology_baselines")
