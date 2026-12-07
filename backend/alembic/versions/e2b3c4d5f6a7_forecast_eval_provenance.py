"""Link full-grid forecast outputs to their evaluation run.

Revision ID: e2b3c4d5f6a7
Revises: d1a2b3c4e5f6
"""

import sqlalchemy as sa

from alembic import op

revision = "e2b3c4d5f6a7"
down_revision = "d1a2b3c4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "forecast_runs",
        sa.Column("eval_run_id", sa.Integer(), nullable=True),
    )
    op.execute(
        """
        UPDATE forecast_runs AS r
        SET eval_run_id = e.id
        FROM forecast_eval_runs AS e
        WHERE r.job_id = e.job_id
        """
    )
    op.create_foreign_key(
        "fk_forecast_runs_eval_run_id_forecast_eval_runs",
        "forecast_runs",
        "forecast_eval_runs",
        ["eval_run_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_forecast_runs_eval_run_id",
        "forecast_runs",
        ["eval_run_id"],
    )
    op.create_unique_constraint(
        "uq_forecast_runs_eval_point",
        "forecast_runs",
        ["eval_run_id", "point_id"],
    )
    op.create_index(
        "ix_forecast_eval_runs_created_at",
        "forecast_eval_runs",
        ["created_at"],
    )
    op.create_check_constraint(
        "ck_forecast_eval_runs_terminal_counts",
        "forecast_eval_runs",
        "completed_points + failed_points <= requested_points",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_forecast_eval_runs_terminal_counts",
        "forecast_eval_runs",
        type_="check",
    )
    op.drop_index(
        "ix_forecast_eval_runs_created_at",
        table_name="forecast_eval_runs",
    )
    op.drop_constraint(
        "uq_forecast_runs_eval_point",
        "forecast_runs",
        type_="unique",
    )
    op.drop_index("ix_forecast_runs_eval_run_id", table_name="forecast_runs")
    op.execute("DELETE FROM forecast_runs WHERE eval_run_id IS NOT NULL")
    op.drop_constraint(
        "fk_forecast_runs_eval_run_id_forecast_eval_runs",
        "forecast_runs",
        type_="foreignkey",
    )
    op.drop_column("forecast_runs", "eval_run_id")
