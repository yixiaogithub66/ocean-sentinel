"""Full-grid forecast evaluation runs, cell metrics and reader view.

Revision ID: d1a2b3c4e5f6
Revises: c0a1b2c3d4e5
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "d1a2b3c4e5f6"
down_revision = "c0a1b2c3d4e5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "forecast_eval_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("job_id", sa.BigInteger(), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("horizon", sa.Integer(), server_default="3", nullable=False),
        sa.Column("requested_points", sa.Integer(), server_default="0", nullable=False),
        sa.Column("completed_points", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failed_points", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "summary",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "parameters",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending','running','completed','failed')",
            name="valid_status",
        ),
        sa.CheckConstraint("horizon BETWEEN 1 AND 3", name="valid_horizon"),
        sa.CheckConstraint(
            "requested_points >= 0 AND completed_points >= 0 AND failed_points >= 0",
            name="nonnegative_counts",
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["worker_jobs.id"],
            name="fk_forecast_eval_runs_job_id_worker_jobs",
            ondelete="SET NULL",
        ),
    )
    op.create_index(
        "ix_forecast_eval_runs_job_id",
        "forecast_eval_runs",
        ["job_id"],
    )
    op.create_index(
        "ix_forecast_eval_runs_status_created",
        "forecast_eval_runs",
        ["status", "created_at"],
    )
    op.create_table(
        "forecast_cell_metrics",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("eval_run_id", sa.Integer(), nullable=False),
        sa.Column("point_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("selected_model", sa.String(length=100), nullable=True),
        sa.Column("trained_until", sa.Date(), nullable=True),
        sa.Column("test_origin_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("selected_mae", sa.Float(), nullable=True),
        sa.Column("baseline_mae", sa.Float(), nullable=True),
        sa.Column("model_mae", sa.Float(), nullable=True),
        sa.Column("skill", sa.Float(), nullable=True),
        sa.Column(
            "metrics",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending','running','completed','failed')",
            name="valid_status",
        ),
        sa.CheckConstraint("test_origin_count >= 0", name="nonnegative_origins"),
        sa.ForeignKeyConstraint(
            ["eval_run_id"],
            ["forecast_eval_runs.id"],
            name="fk_forecast_cell_metrics_eval_run_id_forecast_eval_runs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["point_id"],
            ["monitoring_points.id"],
            name="fk_forecast_cell_metrics_point_id_monitoring_points",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "eval_run_id",
            "point_id",
            name="uq_forecast_cell_metrics_run_point",
        ),
    )
    op.create_index(
        "ix_forecast_cell_metrics_run_status",
        "forecast_cell_metrics",
        ["eval_run_id", "status"],
    )
    op.create_index(
        "ix_forecast_cell_metrics_point",
        "forecast_cell_metrics",
        ["point_id"],
    )
    op.execute(
        """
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
        JOIN public.sea_areas a ON a.id = p.area_id
        """
    )


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS public.v_forecast_grid_summary")
    op.drop_index("ix_forecast_cell_metrics_point", table_name="forecast_cell_metrics")
    op.drop_index("ix_forecast_cell_metrics_run_status", table_name="forecast_cell_metrics")
    op.drop_table("forecast_cell_metrics")
    op.drop_index("ix_forecast_eval_runs_status_created", table_name="forecast_eval_runs")
    op.drop_index("ix_forecast_eval_runs_job_id", table_name="forecast_eval_runs")
    op.drop_table("forecast_eval_runs")
