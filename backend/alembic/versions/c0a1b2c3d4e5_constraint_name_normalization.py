"""Normalize named CHECK constraints created through SQLAlchemy conventions.

Revision ID: c0a1b2c3d4e5
Revises: b9f1c3d4e2a7
"""

from alembic import op

revision = "c0a1b2c3d4e5"
down_revision = "b9f1c3d4e2a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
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
        END $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conname = 'ck_import_runs_valid_data_maturity'
          ) THEN
            ALTER TABLE import_runs
              RENAME CONSTRAINT ck_import_runs_valid_data_maturity
              TO ck_import_runs_ck_import_runs_valid_data_maturity;
          END IF;
          IF EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conname = 'ck_worker_jobs_valid_job_type'
          ) THEN
            ALTER TABLE worker_jobs
              RENAME CONSTRAINT ck_worker_jobs_valid_job_type
              TO ck_worker_jobs_ck_worker_jobs_valid_job_type;
          END IF;
        END $$;
        """
    )
