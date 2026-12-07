"""Controlled Haversine distance function without PostGIS.

Revision ID: g4d5e6f7a8b9
Revises: f3c4d5e6a7b8
"""

from alembic import op

revision = "g4d5e6f7a8b9"
down_revision = "f3c4d5e6a7b8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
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
        $$
        """
    )
    op.execute(
        """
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
        $$
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP FUNCTION IF EXISTS public.ocean_haversine_km("
        "double precision, double precision, double precision, double precision)"
    )
