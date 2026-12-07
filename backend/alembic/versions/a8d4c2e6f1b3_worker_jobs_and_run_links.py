"""Worker job infrastructure and optional links from business runs.

Revision ID: a8d4c2e6f1b3
Revises: c10a760994ab
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "a8d4c2e6f1b3"
down_revision = "c10a760994ab"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "worker_jobs",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("job_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="queued", nullable=False),
        sa.Column("idempotency_key", sa.String(length=200), nullable=False),
        sa.Column("lease_owner", sa.String(length=200), nullable=True),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="3", nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "job_type IN ('import','forecast','forecast_eval','climatology_import')",
            name="ck_worker_jobs_valid_job_type",
        ),
        sa.CheckConstraint(
            "status IN ('queued','running','retrying','completed','failed')",
            name="ck_worker_jobs_valid_status",
        ),
        sa.CheckConstraint(
            "attempt_count >= 0 AND max_attempts >= 1 AND attempt_count <= max_attempts",
            name="ck_worker_jobs_valid_attempts",
        ),
        sa.UniqueConstraint("idempotency_key", name="uq_worker_jobs_idempotency_key"),
    )
    op.create_index(
        "ix_worker_jobs_claim",
        "worker_jobs",
        ["status", "created_at"],
        postgresql_where=sa.text("status IN ('queued','running','retrying')"),
    )
    op.create_index(
        "uq_worker_jobs_active_import",
        "worker_jobs",
        ["job_type"],
        unique=True,
        postgresql_where=sa.text("job_type = 'import' AND status IN ('queued','running','retrying')"),
    )
    op.create_table(
        "worker_job_items",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("job_id", sa.BigInteger(), nullable=False),
        sa.Column("item_key", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="queued", nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued','running','retrying','completed','failed')",
            name="ck_worker_job_items_valid_status",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_worker_job_items_nonnegative_attempts"),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["worker_jobs.id"],
            name="fk_worker_job_items_job_id_worker_jobs",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("job_id", "item_key", name="uq_worker_job_items_job_key"),
    )
    op.create_index("ix_worker_job_items_job_status", "worker_job_items", ["job_id", "status"])
    op.add_column("import_runs", sa.Column("job_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        "fk_import_runs_job_id_worker_jobs",
        "import_runs",
        "worker_jobs",
        ["job_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_import_runs_job_id", "import_runs", ["job_id"])
    op.add_column("forecast_runs", sa.Column("job_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        "fk_forecast_runs_job_id_worker_jobs",
        "forecast_runs",
        "worker_jobs",
        ["job_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_forecast_runs_job_id", "forecast_runs", ["job_id"])


def downgrade() -> None:
    op.drop_index("ix_forecast_runs_job_id", table_name="forecast_runs")
    op.drop_constraint("fk_forecast_runs_job_id_worker_jobs", "forecast_runs", type_="foreignkey")
    op.drop_column("forecast_runs", "job_id")
    op.drop_index("ix_import_runs_job_id", table_name="import_runs")
    op.drop_constraint("fk_import_runs_job_id_worker_jobs", "import_runs", type_="foreignkey")
    op.drop_column("import_runs", "job_id")
    op.drop_index("ix_worker_job_items_job_status", table_name="worker_job_items")
    op.drop_table("worker_job_items")
    op.drop_index("uq_worker_jobs_active_import", table_name="worker_jobs")
    op.drop_index("ix_worker_jobs_claim", table_name="worker_jobs")
    op.drop_table("worker_jobs")
