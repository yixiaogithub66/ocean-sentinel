"""Reference sea areas, NOAA provenance and explicitly defined default thresholds.

Revision ID: c10a760994ab
Revises: 8c71e90ca4bf
"""
import sqlalchemy as sa

from alembic import op

revision = "c10a760994ab"
down_revision = "8c71e90ca4bf"
branch_labels = None
depends_on = None


def upgrade() -> None:
    areas = sa.table("sea_areas", sa.column("code", sa.String), sa.column("name", sa.String), sa.column("description", sa.Text))
    op.bulk_insert(areas, [
        {"code": "bohai", "name": "渤海邻域", "description": "教学展示用经纬度分区：37°N以北、123°E以西；不是法定海域边界"},
        {"code": "yellow", "name": "黄海邻域", "description": "教学展示用经纬度分区：32°N以北其余网格；包含邻近外海，不是法定海域边界"},
        {"code": "east_china", "name": "东海邻域", "description": "教学展示用经纬度分区：23–32°N；包含邻近外海网格，不是法定海域边界"},
        {"code": "south_china", "name": "南海邻域", "description": "教学展示用经纬度分区：23°N以南；包含邻近外海网格，不是法定海域边界"},
    ])
    sources = sa.table("data_sources", sa.column("code", sa.String), sa.column("name", sa.String), sa.column("url", sa.Text), sa.column("description", sa.Text), sa.column("license", sa.Text))
    op.bulk_insert(sources, [{"code": "noaa-oisst-v2.1-final", "name": "NOAA OISST v2.1 日海温网格分析（最终版）", "url": "https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21Agg.csv", "description": "NOAA每日0.25° Level-4格点分析，融合卫星、船舶与浮标资料；网格不等同物理监测站。anomaly为提供方气候态差值。", "license": "NOAA public domain; cite NOAA OISST v2.1 and preserve provenance"}])
    rules = sa.table("alert_rules", sa.column("name", sa.String), sa.column("metric", sa.String), sa.column("operator", sa.String), sa.column("threshold", sa.Float), sa.column("severity", sa.String), sa.column("is_active", sa.Boolean))
    op.bulk_insert(rules, [
        {"name": "提供方暖异常 ≥ 2°C", "metric": "anomaly", "operator": ">=", "threshold": 2.0, "severity": "warning", "is_active": True},
        {"name": "提供方冷异常 ≤ -2°C", "metric": "anomaly", "operator": "<=", "threshold": -2.0, "severity": "warning", "is_active": True},
    ])


def downgrade() -> None:
    # Reference rows can acquire FK dependencies; downgrade must never silently delete observations.
    op.execute("DELETE FROM alert_rules WHERE created_by IS NULL AND name IN ('提供方暖异常 ≥ 2°C','提供方冷异常 ≤ -2°C')")
    op.execute("DELETE FROM data_sources WHERE code='noaa-oisst-v2.1-final'")
    op.execute("DELETE FROM sea_areas WHERE code IN ('bohai','yellow','east_china','south_china')")
