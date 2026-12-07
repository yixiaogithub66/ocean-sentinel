"""Incremental ingestion watermarks, maturity and worker job type.

Revision ID: b9f1c3d4e2a7
Revises: a8d4c2e6f1b3
"""

import sqlalchemy as sa

from alembic import op

revision = "b9f1c3d4e2a7"
down_revision = "a8d4c2e6f1b3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "import_runs",
        sa.Column(
            "data_maturity",
            sa.String(length=16),
            server_default="final",
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "valid_data_maturity",
        "import_runs",
        "data_maturity IN ('preliminary','final')",
    )
    op.create_table(
        "ingestion_watermarks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("latest_complete_date", sa.Date(), nullable=True),
        sa.Column("last_attempted_date", sa.Date(), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("revision_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "latest_complete_date IS NULL OR latest_complete_date >= DATE '1981-09-01'",
            name="ck_ingestion_watermarks_plausible_complete_date",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name="fk_ingestion_watermarks_source_id_data_sources",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_ingestion_watermarks_source",
        "ingestion_watermarks",
        ["source_id"],
        unique=True,
    )
    # The ORM naming convention prefixes check-constraint names once.  The
    # original A8 constraint is already normalized, while databases that
    # passed through the pre-C0 migration may carry the doubled name.
    # Drop either spelling explicitly so a downgrade/upgrade round trip is
    # idempotent and does not depend on Alembic's convention expansion.
    op.execute(
        """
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
        END $$;
        """
    )
    op.create_check_constraint(
        "valid_job_type",
        "worker_jobs",
        "job_type IN ('import','incremental_sync','forecast','forecast_eval','climatology_import')",
    )
    op.drop_index("uq_worker_jobs_active_import", table_name="worker_jobs")
    op.create_index(
        "uq_worker_jobs_active_import",
        "worker_jobs",
        ["job_type"],
        unique=True,
        postgresql_where=sa.text(
            "job_type IN ('import','incremental_sync') "
            "AND status IN ('queued','running','retrying')"
        ),
    )
    op.execute(
        """
        INSERT INTO ingestion_watermarks (source_id)
        SELECT id FROM data_sources WHERE code = 'noaa-oisst-v2.1-final'
        ON CONFLICT (source_id) DO NOTHING
        """
    )


def downgrade() -> None:
    # The previous revision cannot represent incremental_sync jobs. Remove
    # those job rows before restoring the narrower check constraint; linked
    # import_runs keep their history and have job_id set to NULL by the FK.
    op.execute("DELETE FROM worker_jobs WHERE job_type = 'incremental_sync'")
    op.drop_index("uq_worker_jobs_active_import", table_name="worker_jobs")
    op.create_index(
        "uq_worker_jobs_active_import",
        "worker_jobs",
        ["job_type"],
        unique=True,
        postgresql_where=sa.text(
            "job_type = 'import' AND status IN ('queued','running','retrying')"
        ),
    )
    op.execute(
        "ALTER TABLE worker_jobs DROP CONSTRAINT IF EXISTS "
        "ck_worker_jobs_valid_job_type"
    )
    op.execute(
        "ALTER TABLE worker_jobs DROP CONSTRAINT IF EXISTS "
        "ck_worker_jobs_ck_worker_jobs_valid_job_type"
    )
    op.execute(
        "ALTER TABLE worker_jobs ADD CONSTRAINT ck_worker_jobs_valid_job_type "
        "CHECK (job_type IN ('import','forecast','forecast_eval','climatology_import'))"
    )
    op.drop_index("ix_ingestion_watermarks_source", table_name="ingestion_watermarks")
    op.drop_table("ingestion_watermarks")
    op.execute(
        "ALTER TABLE import_runs DROP CONSTRAINT IF EXISTS "
        "ck_import_runs_valid_data_maturity"
    )
    op.execute(
        "ALTER TABLE import_runs DROP CONSTRAINT IF EXISTS "
        "ck_import_runs_ck_import_runs_valid_data_maturity"
    )
    op.drop_column("import_runs", "data_maturity")
