import csv
import io
from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select

from app.api.common import audit, commit, flush, paginate, row_dict
from app.dependencies import Db, require_roles
from app.models import (
    Alert,
    AlertRule,
    DataSource,
    Forecast,
    ForecastRun,
    MonitoringPoint,
    Observation,
    SeaArea,
    User,
)
from app.schemas import ForecastRequest, PointCreate, PointUpdate, RuleCreate, RuleUpdate

router = APIRouter(tags=["海温数据"], dependencies=[Depends(require_roles("admin", "analyst", "viewer"))])
Analyst = Annotated[User, Depends(require_roles("admin", "analyst"))]
Admin = Annotated[User, Depends(require_roles("admin"))]
Page = Annotated[int, Query(ge=1, le=1_000_000)]
PageSize = Annotated[int, Query(ge=1, le=200)]


def point_columns():
    return [MonitoringPoint.id, MonitoringPoint.name, MonitoringPoint.code, MonitoringPoint.latitude, MonitoringPoint.longitude, MonitoringPoint.area_id, MonitoringPoint.kind, MonitoringPoint.is_active]


def observation_query(point_id: int | None, area_id: int | None, start_date: date | None, end_date: date | None):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "开始日期不得晚于结束日期")
    query = select(Observation.id, Observation.point_id, MonitoringPoint.name.label("point_name"), SeaArea.name.label("area_name"), Observation.observed_on, Observation.sst, Observation.anomaly, Observation.source_id, Observation.quality_flag).join(MonitoringPoint, Observation.point_id == MonitoringPoint.id).join(SeaArea)
    if point_id:
        query = query.where(Observation.point_id == point_id)
    if area_id:
        query = query.where(MonitoringPoint.area_id == area_id)
    if start_date:
        query = query.where(Observation.observed_on >= start_date)
    if end_date:
        query = query.where(Observation.observed_on <= end_date)
    return query.order_by(Observation.observed_on.desc(), Observation.point_id, Observation.id)


def alert_query():
    return select(Alert.id, Alert.point_id, MonitoringPoint.name.label("point_name"), Alert.rule_id, Alert.observed_on, Alert.severity, Alert.status, Alert.message, Alert.actual_value, Alert.threshold, Alert.acknowledged_at, Alert.created_at).join(MonitoringPoint, Alert.point_id == MonitoringPoint.id)


@router.get("/areas")
def areas(db: Db) -> list[dict]:
    return [row_dict(area) for area in db.scalars(select(SeaArea).order_by(SeaArea.id))]


@router.get("/points")
def points(db: Db, area_id: int | None = None, search: str = Query(default="", max_length=100), page: Page = 1, page_size: PageSize = 50) -> dict:
    latest = select(Observation.point_id, Observation.sst.label("latest_sst"), Observation.anomaly.label("latest_anomaly"), Observation.observed_on.label("latest_date"), func.row_number().over(partition_by=Observation.point_id, order_by=(Observation.observed_on.desc(), Observation.id.desc())).label("rank")).subquery()
    query = select(*point_columns(), latest.c.latest_sst, latest.c.latest_anomaly, latest.c.latest_date).outerjoin(latest, (latest.c.point_id == MonitoringPoint.id) & (latest.c.rank == 1))
    if area_id:
        query = query.where(MonitoringPoint.area_id == area_id)
    if search:
        query = query.where(MonitoringPoint.name.ilike(f"%{search}%") | MonitoringPoint.code.ilike(f"%{search}%"))
    return paginate(db, query.order_by(MonitoringPoint.id), page, page_size)


@router.post("/points", status_code=201)
def create_point(body: PointCreate, db: Db, user: Admin) -> dict:
    if not db.get(SeaArea, body.area_id):
        raise HTTPException(422, "海域不存在")
    point = MonitoringPoint(**body.model_dump())
    db.add(point)
    flush(db)
    audit(db, user.id, "point.create", "monitoring_point", point.id, {"kind": body.kind})
    commit(db)
    return row_dict(point)


@router.patch("/points/{point_id}")
def update_point(point_id: int, body: PointUpdate, db: Db, user: Admin) -> dict:
    point = db.get(MonitoringPoint, point_id)
    if not point:
        raise HTTPException(404, "网格点不存在")
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if "area_id" in changes and not db.get(SeaArea, changes["area_id"]):
        raise HTTPException(422, "海域不存在")
    for key, value in changes.items():
        setattr(point, key, value)
    audit(db, user.id, "point.update", "monitoring_point", point.id, changes)
    commit(db)
    return row_dict(point)


@router.get("/observations/export")
def export_observations(db: Db, point_id: int | None = None, area_id: int | None = None, start_date: date | None = None, end_date: date | None = None):
    query = observation_query(point_id, area_id, start_date, end_date)
    count = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    if count > 100_000:
        raise HTTPException(422, "导出最多100000条，请缩小海域或日期范围")
    rows = db.execute(query).mappings().all()
    output = io.StringIO(newline="")
    columns = ["id", "point_id", "point_name", "area_name", "observed_on", "sst", "anomaly", "source_id", "quality_flag"]
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    for row in rows:
        # Spreadsheet clients must not execute formulas in free text labels.
        writer.writerow({key: "'" + value if isinstance(value, str) and value.startswith(("=", "+", "-", "@")) else value for key, value in row.items()})
    payload = "\ufeff" + output.getvalue()
    return StreamingResponse(iter([payload]), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="ocean_observations.csv"', "X-Export-Row-Count": str(count)})


@router.get("/observations")
def observations(db: Db, point_id: int | None = None, area_id: int | None = None, start_date: date | None = None, end_date: date | None = None, page: Page = 1, page_size: PageSize = 50) -> dict:
    return paginate(db, observation_query(point_id, area_id, start_date, end_date), page, page_size)


@router.get("/points/{point_id}/series")
def series(point_id: int, db: Db, start_date: date | None = None, end_date: date | None = None) -> dict:
    point = db.get(MonitoringPoint, point_id)
    if not point:
        raise HTTPException(404, "网格点不存在")
    query = observation_query(point_id, None, start_date, end_date).order_by(None).order_by(Observation.observed_on)
    rows = db.execute(query.limit(5001)).mappings().all()
    if len(rows) > 5000:
        raise HTTPException(422, "时间序列最多5000条，请缩小日期范围")
    return {"point": row_dict(point), "items": [{key: row[key] for key in ("observed_on", "sst", "anomaly")} for row in rows]}


@router.get("/dashboard")
def dashboard(db: Db, area_id: int | None = None) -> dict:
    filters = [MonitoringPoint.area_id == area_id] if area_id else []
    stats = db.execute(select(func.min(Observation.observed_on), func.max(Observation.observed_on), func.count(Observation.id)).join(MonitoringPoint, Observation.point_id == MonitoringPoint.id).where(*filters)).one()
    earliest, latest, count = stats
    point_count = db.scalar(select(func.count()).select_from(MonitoringPoint).where(MonitoringPoint.is_active, *filters)) or 0
    active_count = db.scalar(select(func.count()).select_from(Alert).join(MonitoringPoint, Alert.point_id == MonitoringPoint.id).where(Alert.status == "active", *filters)) or 0
    area_rows = db.execute(select(SeaArea.id, SeaArea.name, func.count(MonitoringPoint.id).label("point_count")).outerjoin(MonitoringPoint, (MonitoringPoint.area_id == SeaArea.id) & MonitoringPoint.is_active).group_by(SeaArea.id).order_by(SeaArea.id)).mappings().all()
    result = {"latest_date": latest, "observation_count": count, "point_count": point_count, "active_alert_count": active_count, "mean_sst": None, "mean_anomaly": None, "source_name": None, "coverage_start": earliest, "coverage_end": latest, "areas": [], "trend": [], "points": [], "recent_alerts": [], "dataset_kind": "NOAA gridded analysis cells; not physical stations", "stale_days": (date.today() - latest).days if latest else None}
    area_means = {}
    if latest:
        means = db.execute(select(func.avg(Observation.sst), func.avg(Observation.anomaly)).join(MonitoringPoint, Observation.point_id == MonitoringPoint.id).where(Observation.observed_on == latest, *filters)).one()
        result["mean_sst"], result["mean_anomaly"] = means
        result["source_name"] = db.scalar(select(DataSource.name).join(Observation, Observation.source_id == DataSource.id).join(MonitoringPoint, Observation.point_id == MonitoringPoint.id).where(Observation.observed_on == latest, *filters).limit(1))
        area_means = {row.area_id: (row.sst, row.anomaly) for row in db.execute(select(MonitoringPoint.area_id, func.avg(Observation.sst).label("sst"), func.avg(Observation.anomaly).label("anomaly")).join(Observation, Observation.point_id == MonitoringPoint.id).where(Observation.observed_on == latest).group_by(MonitoringPoint.area_id))}
        result["trend"] = [dict(row) for row in db.execute(select(Observation.observed_on.label("date"), func.avg(Observation.sst).label("sst"), func.avg(Observation.anomaly).label("anomaly")).join(MonitoringPoint, Observation.point_id == MonitoringPoint.id).where(Observation.observed_on >= latest - timedelta(days=89), *filters).group_by(Observation.observed_on).order_by(Observation.observed_on)).mappings()]
        result["points"] = [dict(row) for row in db.execute(select(*point_columns(), Observation.sst, Observation.anomaly, Observation.observed_on).join(Observation, Observation.point_id == MonitoringPoint.id).where(Observation.observed_on == latest, MonitoringPoint.is_active, *filters).order_by(MonitoringPoint.id).limit(5000)).mappings()]
    result["areas"] = [{**dict(row), "mean_sst": area_means.get(row["id"], (None, None))[0], "mean_anomaly": area_means.get(row["id"], (None, None))[1]} for row in area_rows if not area_id or row["id"] == area_id]
    result["recent_alerts"] = [dict(row) for row in db.execute(alert_query().where(*filters).order_by(Alert.observed_on.desc(), Alert.id.desc()).limit(8)).mappings()]
    return result


@router.get("/alert-rules")
def alert_rules(db: Db) -> list[dict]:
    return [row_dict(rule) for rule in db.scalars(select(AlertRule).order_by(AlertRule.id))]


@router.post("/alert-rules", status_code=201)
def create_rule(body: RuleCreate, db: Db, user: Admin) -> dict:
    rule = AlertRule(**body.model_dump(), created_by=user.id)
    db.add(rule)
    flush(db)
    audit(db, user.id, "rule.create", "alert_rule", rule.id, body.model_dump())
    commit(db)
    return row_dict(rule)


@router.patch("/alert-rules/{rule_id}")
def update_rule(rule_id: int, body: RuleUpdate, db: Db, user: Admin) -> dict:
    rule = db.get(AlertRule, rule_id)
    if not rule:
        raise HTTPException(404, "规则不存在")
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in changes.items():
        setattr(rule, key, value)
    audit(db, user.id, "rule.update", "alert_rule", rule_id, changes)
    commit(db)
    return row_dict(rule)


@router.get("/alerts")
def alerts(db: Db, status: str | None = Query(default=None, pattern="^(active|acknowledged)$"), severity: str | None = Query(default=None, pattern="^(info|warning|critical)$"), page: Page = 1, page_size: PageSize = 50) -> dict:
    query = alert_query()
    if status:
        query = query.where(Alert.status == status)
    if severity:
        query = query.where(Alert.severity == severity)
    return paginate(db, query.order_by(Alert.observed_on.desc(), Alert.id.desc()), page, page_size)


@router.post("/alerts/evaluate")
def evaluate(db: Db, user: Analyst) -> dict:
    from app.services.alerts import evaluate_alerts
    result = evaluate_alerts(db)
    audit(db, user.id, "alerts.evaluate", "alert", details=result)
    commit(db)
    return result


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge(alert_id: int, db: Db, user: Analyst) -> dict:
    alert = db.get(Alert, alert_id, with_for_update=True)
    if not alert:
        raise HTTPException(404, "预警不存在")
    if alert.status != "acknowledged":
        alert.status = "acknowledged"
        alert.acknowledged_by = user.id
        alert.acknowledged_at = datetime.now(UTC)
        audit(db, user.id, "alert.acknowledge", "alert", alert_id)
        commit(db)
    return dict(db.execute(alert_query().where(Alert.id == alert_id)).mappings().one())


@router.get("/forecasts")
def forecasts(db: Db, point_id: int | None = None) -> dict:
    query = select(ForecastRun, MonitoringPoint.name).join(MonitoringPoint, ForecastRun.point_id == MonitoringPoint.id)
    if point_id:
        query = query.where(ForecastRun.point_id == point_id)
    runs = db.execute(query.order_by(ForecastRun.created_at.desc(), ForecastRun.id.desc()).limit(30)).all()
    run_ids = [run.id for run, _ in runs]
    items = db.scalars(select(Forecast).where(Forecast.run_id.in_(run_ids)).order_by(Forecast.run_id.desc(), Forecast.horizon)).all() if run_ids else []
    return {"runs": [{**row_dict(run), "point_name": name} for run, name in runs], "items": [row_dict(item) for item in items]}


@router.post("/forecasts/run")
def forecast_run(body: ForecastRequest, db: Db, user: Analyst) -> dict:
    from app.services.forecasting import run_forecast
    point = db.get(MonitoringPoint, body.point_id)
    if not point:
        raise HTTPException(404, "网格点不存在")
    try:
        result = run_forecast(db, point_id=body.point_id, horizon=body.horizon)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from None
    audit(db, user.id, "forecast.run", "forecast_run", result.get("run_id"), {"point_id": body.point_id, "horizon": body.horizon})
    commit(db)
    return result
