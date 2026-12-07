import csv
import io
import math
from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.exc import IntegrityError

from app.api.common import audit, commit, flush, paginate, row_dict
from app.dependencies import Db, require_roles
from app.models import (
    Alert,
    AlertRule,
    ClimatologyBaseline,
    DataSource,
    Forecast,
    ForecastEvalRun,
    ForecastRun,
    MarineHeatwaveEvent,
    MonitoringPoint,
    Observation,
    SeaArea,
    User,
    WorkerJob,
)
from app.schemas import (
    ForecastEvalRequest,
    ForecastRequest,
    MHWEvaluateRequest,
    PointCreate,
    PointUpdate,
    RuleCreate,
    RuleUpdate,
)

router = APIRouter(tags=["海温数据"], dependencies=[Depends(require_roles("admin", "analyst", "viewer"))])
Analyst = Annotated[User, Depends(require_roles("admin", "analyst"))]
Admin = Annotated[User, Depends(require_roles("admin"))]
Page = Annotated[int, Query(ge=1, le=1_000_000)]
PageSize = Annotated[int, Query(ge=1, le=200)]


def _csv_safe(value: object) -> object:
    if not isinstance(value, str):
        return value
    if value.lstrip(" \t\r\n\u00a0").startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def spatial_filters(
    center_lat: float | None,
    center_lon: float | None,
    radius_km: float | None,
) -> list:
    values = (center_lat, center_lon, radius_km)
    if all(value is None for value in values):
        return []
    if any(value is None for value in values):
        raise HTTPException(422, "中心纬度、中心经度和半径必须同时提供")
    assert center_lat is not None and center_lon is not None and radius_km is not None
    if not (-90 <= center_lat <= 90 and -180 <= center_lon <= 180):
        raise HTTPException(422, "中心经纬度超出范围")
    if not (0 < radius_km <= 20_000):
        raise HTTPException(422, "半径必须大于0且不超过20000公里")
    filters = [
        func.ocean_haversine_km(
            MonitoringPoint.latitude,
            MonitoringPoint.longitude,
            center_lat,
            center_lon,
        )
        <= radius_km
    ]
    latitude_delta = radius_km / 111.32
    south = max(-90.0, center_lat - latitude_delta)
    north = min(90.0, center_lat + latitude_delta)
    if latitude_delta < 180:
        filters.append(MonitoringPoint.latitude.between(south, north))
    cosine = max(abs(math.cos(math.radians(center_lat))), 1e-9)
    longitude_delta = radius_km / (111.32 * cosine)
    if longitude_delta < 180:
        west = center_lon - longitude_delta
        east = center_lon + longitude_delta
        if west < -180:
            filters.append(
                or_(
                    MonitoringPoint.longitude >= west + 360,
                    MonitoringPoint.longitude <= east,
                )
            )
        elif east > 180:
            filters.append(
                or_(
                    MonitoringPoint.longitude >= west,
                    MonitoringPoint.longitude <= east - 360,
                )
            )
        else:
            filters.append(MonitoringPoint.longitude.between(west, east))
    return filters


def point_columns():
    return [MonitoringPoint.id, MonitoringPoint.name, MonitoringPoint.code, MonitoringPoint.latitude, MonitoringPoint.longitude, MonitoringPoint.area_id, MonitoringPoint.kind, MonitoringPoint.is_active]


def observation_query(
    point_id: int | None,
    area_id: int | None,
    start_date: date | None,
    end_date: date | None,
    center_lat: float | None = None,
    center_lon: float | None = None,
    radius_km: float | None = None,
):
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
    spatial = spatial_filters(center_lat, center_lon, radius_km)
    if spatial:
        query = query.where(*spatial)
    return query.order_by(Observation.observed_on.desc(), Observation.point_id, Observation.id)


def alert_query():
    return select(Alert.id, Alert.point_id, MonitoringPoint.name.label("point_name"), Alert.rule_id, Alert.observed_on, Alert.severity, Alert.status, Alert.message, Alert.actual_value, Alert.threshold, Alert.acknowledged_at, Alert.created_at).join(MonitoringPoint, Alert.point_id == MonitoringPoint.id)


@router.get("/areas")
def areas(db: Db) -> list[dict]:
    return [row_dict(area) for area in db.scalars(select(SeaArea).order_by(SeaArea.id))]


@router.get("/points")
def points(
    db: Db,
    area_id: int | None = None,
    search: str = Query(default="", max_length=100),
    center_lat: float | None = Query(default=None, ge=-90, le=90),
    center_lon: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float | None = Query(default=None, gt=0, le=20_000),
    page: Page = 1,
    page_size: PageSize = 50,
) -> dict:
    latest = select(Observation.point_id, Observation.sst.label("latest_sst"), Observation.anomaly.label("latest_anomaly"), Observation.observed_on.label("latest_date"), func.row_number().over(partition_by=Observation.point_id, order_by=(Observation.observed_on.desc(), Observation.id.desc())).label("rank")).subquery()
    query = select(*point_columns(), latest.c.latest_sst, latest.c.latest_anomaly, latest.c.latest_date).outerjoin(latest, (latest.c.point_id == MonitoringPoint.id) & (latest.c.rank == 1))
    if area_id:
        query = query.where(MonitoringPoint.area_id == area_id)
    if search:
        query = query.where(MonitoringPoint.name.ilike(f"%{search}%") | MonitoringPoint.code.ilike(f"%{search}%"))
    spatial = spatial_filters(center_lat, center_lon, radius_km)
    if spatial:
        query = query.where(*spatial)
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
def export_observations(
    db: Db,
    point_id: int | None = None,
    area_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    center_lat: float | None = Query(default=None, ge=-90, le=90),
    center_lon: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float | None = Query(default=None, gt=0, le=20_000),
):
    query = observation_query(
        point_id,
        area_id,
        start_date,
        end_date,
        center_lat,
        center_lon,
        radius_km,
    )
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
        writer.writerow({key: _csv_safe(value) for key, value in row.items()})
    payload = "\ufeff" + output.getvalue()
    return StreamingResponse(iter([payload]), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="ocean_observations.csv"', "X-Export-Row-Count": str(count)})


@router.get("/observations")
def observations(
    db: Db,
    point_id: int | None = None,
    area_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    center_lat: float | None = Query(default=None, ge=-90, le=90),
    center_lon: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float | None = Query(default=None, gt=0, le=20_000),
    page: Page = 1,
    page_size: PageSize = 50,
) -> dict:
    return paginate(
        db,
        observation_query(
            point_id,
            area_id,
            start_date,
            end_date,
            center_lat,
            center_lon,
            radius_km,
        ),
        page,
        page_size,
    )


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
def dashboard(
    db: Db,
    area_id: int | None = None,
    center_lat: float | None = Query(default=None, ge=-90, le=90),
    center_lon: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float | None = Query(default=None, gt=0, le=20_000),
) -> dict:
    spatial = spatial_filters(center_lat, center_lon, radius_km)
    filters = ([MonitoringPoint.area_id == area_id] if area_id else []) + spatial
    stats = db.execute(select(func.min(Observation.observed_on), func.max(Observation.observed_on), func.count(Observation.id)).join(MonitoringPoint, Observation.point_id == MonitoringPoint.id).where(*filters)).one()
    earliest, latest, count = stats
    point_count = db.scalar(select(func.count()).select_from(MonitoringPoint).where(MonitoringPoint.is_active, *filters)) or 0
    active_count = db.scalar(select(func.count()).select_from(Alert).join(MonitoringPoint, Alert.point_id == MonitoringPoint.id).where(Alert.status == "active", *filters)) or 0
    area_rows = db.execute(select(SeaArea.id, SeaArea.name, func.count(MonitoringPoint.id).label("point_count")).outerjoin(MonitoringPoint, and_(MonitoringPoint.area_id == SeaArea.id, MonitoringPoint.is_active, *spatial)).group_by(SeaArea.id).order_by(SeaArea.id)).mappings().all()
    result = {"latest_date": latest, "observation_count": count, "point_count": point_count, "active_alert_count": active_count, "mean_sst": None, "mean_anomaly": None, "source_name": None, "coverage_start": earliest, "coverage_end": latest, "areas": [], "trend": [], "points": [], "recent_alerts": [], "dataset_kind": "NOAA gridded analysis cells; not physical stations", "stale_days": (date.today() - latest).days if latest else None}
    area_means = {}
    if latest:
        means = db.execute(select(func.avg(Observation.sst), func.avg(Observation.anomaly)).join(MonitoringPoint, Observation.point_id == MonitoringPoint.id).where(Observation.observed_on == latest, *filters)).one()
        result["mean_sst"], result["mean_anomaly"] = means
        result["source_name"] = db.scalar(select(DataSource.name).join(Observation, Observation.source_id == DataSource.id).join(MonitoringPoint, Observation.point_id == MonitoringPoint.id).where(Observation.observed_on == latest, *filters).limit(1))
        area_means = {row.area_id: (row.sst, row.anomaly) for row in db.execute(select(MonitoringPoint.area_id, func.avg(Observation.sst).label("sst"), func.avg(Observation.anomaly).label("anomaly")).join(Observation, Observation.point_id == MonitoringPoint.id).where(Observation.observed_on == latest, *filters).group_by(MonitoringPoint.area_id))}
        result["trend"] = [dict(row) for row in db.execute(select(Observation.observed_on.label("date"), func.avg(Observation.sst).label("sst"), func.avg(Observation.anomaly).label("anomaly")).join(MonitoringPoint, Observation.point_id == MonitoringPoint.id).where(Observation.observed_on >= latest - timedelta(days=89), *filters).group_by(Observation.observed_on).order_by(Observation.observed_on)).mappings()]
        result["points"] = [dict(row) for row in db.execute(select(*point_columns(), Observation.sst, Observation.anomaly, Observation.observed_on).join(Observation, Observation.point_id == MonitoringPoint.id).where(Observation.observed_on == latest, MonitoringPoint.is_active, *filters).order_by(MonitoringPoint.id).limit(5000)).mappings()]
    result["areas"] = [{**dict(row), "mean_sst": area_means.get(row["id"], (None, None))[0], "mean_anomaly": area_means.get(row["id"], (None, None))[1]} for row in area_rows if (not area_id or row["id"] == area_id) and (not spatial or row["point_count"])]
    result["recent_alerts"] = [dict(row) for row in db.execute(alert_query().where(*filters).order_by(Alert.observed_on.desc(), Alert.id.desc()).limit(8)).mappings()]
    result["spatial_filter"] = (
        {
            "center_lat": center_lat,
            "center_lon": center_lon,
            "radius_km": radius_km,
            "distance_method": "ocean_haversine_km; spherical WGS84 mean Earth radius",
        }
        if spatial
        else None
    )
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
def forecasts(
    db: Db,
    point_id: int | None = None,
    include_eval: bool = False,
) -> dict:
    query = (
        select(
            ForecastRun,
            MonitoringPoint.name,
            WorkerJob.status.label("job_status"),
            WorkerJob.attempt_count.label("job_attempt_count"),
            WorkerJob.max_attempts.label("job_max_attempts"),
            WorkerJob.heartbeat_at.label("job_heartbeat_at"),
            WorkerJob.lease_expires_at.label("job_lease_expires_at"),
        )
        .join(MonitoringPoint, ForecastRun.point_id == MonitoringPoint.id)
        .outerjoin(WorkerJob, ForecastRun.job_id == WorkerJob.id)
    )
    if not include_eval:
        query = query.where(ForecastRun.eval_run_id.is_(None))
    if point_id:
        query = query.where(ForecastRun.point_id == point_id)
    runs = db.execute(query.order_by(ForecastRun.created_at.desc(), ForecastRun.id.desc()).limit(30)).all()
    run_ids = [row[0].id for row in runs]
    items = db.scalars(select(Forecast).where(Forecast.run_id.in_(run_ids)).order_by(Forecast.run_id.desc(), Forecast.horizon)).all() if run_ids else []
    return {
        "runs": [
            {
                **row_dict(row[0]),
                "point_name": row[1],
                "job_status": row.job_status,
                "job_attempt_count": row.job_attempt_count,
                "job_max_attempts": row.job_max_attempts,
                "job_heartbeat_at": row.job_heartbeat_at,
                "job_lease_expires_at": row.job_lease_expires_at,
            }
            for row in runs
        ],
        "items": [row_dict(item) for item in items],
    }


def _eval_run_payload(db: Db, run: ForecastEvalRun) -> dict:
    job = db.get(WorkerJob, run.job_id) if run.job_id is not None else None
    return {
        **row_dict(run),
        "job_status": job.status if job is not None else None,
        "job_attempt_count": job.attempt_count if job is not None else None,
        "job_max_attempts": job.max_attempts if job is not None else None,
        "job_heartbeat_at": job.heartbeat_at if job is not None else None,
        "job_lease_expires_at": job.lease_expires_at if job is not None else None,
    }


def _grid_summary(db: Db, run: ForecastEvalRun) -> dict:
    cells = [
        dict(row)
        for row in db.execute(
            text(
                """
                SELECT eval_run_id, point_id, point_name, point_code,
                       latitude, longitude, area_id, area_name,
                       run_status, horizon, run_created_at, run_finished_at,
                       cell_status, selected_model, trained_until,
                       test_origin_count, selected_mae, baseline_mae,
                       model_mae, skill, metrics, error_message
                FROM public.v_forecast_grid_summary
                WHERE eval_run_id = :eval_run_id
                ORDER BY CASE WHEN cell_status = 'completed' THEN 0 ELSE 1 END,
                         selected_mae NULLS LAST, point_id
                """
            ),
            {"eval_run_id": run.id},
        ).mappings()
    ]
    return {"run": _eval_run_payload(db, run), "cells": cells}


@router.get("/forecasts/evaluations")
def forecast_evaluations(db: Db) -> list[dict]:
    runs = db.execute(
        select(ForecastEvalRun)
        .order_by(ForecastEvalRun.created_at.desc(), ForecastEvalRun.id.desc())
        .limit(30)
    ).scalars().all()
    return [_eval_run_payload(db, run) for run in runs]


@router.get("/forecasts/evaluations/{eval_run_id}")
def forecast_evaluation(eval_run_id: int, db: Db) -> dict:
    run = db.get(ForecastEvalRun, eval_run_id)
    if run is None:
        raise HTTPException(404, "全海域回测运行不存在")
    return _grid_summary(db, run)


@router.get("/forecasts/grid-summary")
def forecast_grid_summary(db: Db) -> dict:
    run = db.scalar(
        select(ForecastEvalRun)
        .order_by(ForecastEvalRun.created_at.desc(), ForecastEvalRun.id.desc())
        .limit(1)
    )
    if run is None:
        return {"run": None, "cells": []}
    return _grid_summary(db, run)


@router.get("/alerts/mhw/status")
def marine_heatwave_status(db: Db) -> dict:
    from app.services.marine_heatwave_service import climatology_status
    from app.services.ocean_data import SOURCE_CODE

    status = climatology_status(db)
    baseline = status.get("baseline")
    event_count = 0
    if baseline is not None:
        event_count = int(
            db.scalar(
                select(func.count())
                .select_from(MarineHeatwaveEvent)
                .where(MarineHeatwaveEvent.baseline_id == baseline["id"])
            )
            or 0
        )
    coverage_start, coverage_end, observation_count = db.execute(
        select(
            func.min(Observation.observed_on),
            func.max(Observation.observed_on),
            func.count(),
        )
        .join(DataSource, Observation.source_id == DataSource.id)
        .where(DataSource.code == SOURCE_CODE)
    ).one()
    return {
        **status,
        "event_count": event_count,
        "coverage_start": coverage_start,
        "coverage_end": coverage_end,
        "observation_count": observation_count,
        "data_cutoff": coverage_end,
        "stale_days": (date.today() - coverage_end).days if coverage_end else None,
    }


@router.get("/alerts/mhw")
def marine_heatwaves(
    db: Db,
    point_id: int | None = Query(default=None, gt=0),
    area_id: int | None = Query(default=None, gt=0),
    baseline_id: int | None = Query(default=None, gt=0),
    start_date: date | None = None,
    end_date: date | None = None,
    page: Page = 1,
    page_size: PageSize = 25,
) -> dict:
    from app.services.marine_heatwave_service import (
        baseline_status,
        climatology_status,
    )

    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "开始日期不得晚于结束日期")
    status = climatology_status(db)
    if baseline_id is not None:
        baseline = db.get(ClimatologyBaseline, baseline_id)
        if baseline is None:
            raise HTTPException(404, "气候态基线不存在")
        status = baseline_status(db, baseline)
    baseline = status.get("baseline")
    filters = []
    if baseline is not None:
        filters.append(MarineHeatwaveEvent.baseline_id == baseline["id"])
    if not status["detection_ready"]:
        return {
            **status,
            "items": [],
            "total": 0,
            "page": page,
            "page_size": page_size,
        }
    if point_id:
        filters.append(MarineHeatwaveEvent.point_id == point_id)
    if area_id:
        filters.append(MonitoringPoint.area_id == area_id)
    if start_date:
        filters.append(MarineHeatwaveEvent.end_date >= start_date)
    if end_date:
        filters.append(MarineHeatwaveEvent.start_date <= end_date)
    base = (
        select(
            MarineHeatwaveEvent,
            MonitoringPoint.name.label("point_name"),
            MonitoringPoint.code.label("point_code"),
            MonitoringPoint.latitude,
            MonitoringPoint.longitude,
            MonitoringPoint.area_id,
            SeaArea.name.label("area_name"),
            ClimatologyBaseline.baseline_years,
        )
        .join(MonitoringPoint, MarineHeatwaveEvent.point_id == MonitoringPoint.id)
        .join(SeaArea, MonitoringPoint.area_id == SeaArea.id)
        .join(
            ClimatologyBaseline,
            MarineHeatwaveEvent.baseline_id == ClimatologyBaseline.id,
        )
        .where(*filters)
    )
    total = int(
        db.scalar(
            select(func.count())
            .select_from(MarineHeatwaveEvent)
            .join(MonitoringPoint, MarineHeatwaveEvent.point_id == MonitoringPoint.id)
            .where(*filters)
        )
        or 0
    )
    rows = db.execute(
        base.order_by(
            MarineHeatwaveEvent.start_date.desc(),
            MarineHeatwaveEvent.point_id,
            MarineHeatwaveEvent.id,
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        {
            **row_dict(row[0]),
            "event_id": row[0].id,
            "point_name": row.point_name,
            "point_code": row.point_code,
            "latitude": row.latitude,
            "longitude": row.longitude,
            "area_id": row.area_id,
            "area_name": row.area_name,
            "baseline_years": row.baseline_years,
            "climatology_status": "standard_30y",
            "method": status["method"],
            "dataset_kind": "NOAA gridded analysis cells; not physical stations",
        }
        for row in rows
    ]
    return {
        **status,
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/alerts/mhw/evaluate")
def evaluate_marine_heatwaves(
    db: Db,
    user: Analyst,
    body: MHWEvaluateRequest | None = None,
) -> dict:
    from app.services.marine_heatwave_service import evaluate_marine_heatwaves

    result = evaluate_marine_heatwaves(
        db,
        baseline_id=body.baseline_id if body else None,
    )
    audit(
        db,
        user.id,
        "mhw.evaluate",
        "climatology_baseline",
        (result.get("baseline") or {}).get("id"),
        {
            "climatology_status": result["climatology_status"],
            "events_created": result.get("events_created", 0),
        },
    )
    commit(db)
    return result


@router.post("/forecasts/evaluate")
def forecast_evaluate(
    body: ForecastEvalRequest, response: Response, db: Db, user: Analyst
) -> dict:
    from app.services.job_manager import JobConflictError, create_forecast_eval_job

    try:
        job, run, created = create_forecast_eval_job(
            db,
            horizon=body.horizon,
        )
    except (IntegrityError, JobConflictError):
        db.rollback()
        raise HTTPException(409, "全海域回测任务提交冲突，请稍后重试") from None
    if created:
        audit(
            db,
            user.id,
            "forecast.evaluate",
            "forecast_eval_run",
            run.id,
            {"horizon": body.horizon, "job_id": job.id},
        )
    commit(db)
    response.status_code = 202
    return {
        "eval_run_id": run.id,
        "run_id": run.id,
        "status": run.status,
        "horizon": body.horizon,
        "job_id": job.id,
    }


@router.post("/forecasts/run")
def forecast_run(body: ForecastRequest, response: Response, db: Db, user: Analyst) -> dict:
    point = db.get(MonitoringPoint, body.point_id)
    if not point:
        raise HTTPException(404, "网格点不存在")
    from app.services.job_manager import create_forecast_job

    if not point.is_active:
        raise HTTPException(422, "网格不存在或已停用")
    try:
        job, run, created = create_forecast_job(
            db,
            point_id=body.point_id,
            horizon=body.horizon,
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "预测任务提交冲突，请稍后重试") from None
    if created:
        audit(
            db,
            user.id,
            "forecast.run",
            "forecast_run",
            run.id,
            {"point_id": body.point_id, "horizon": body.horizon, "job_id": job.id},
        )
    commit(db)
    response.status_code = 202
    return {
        "run_id": run.id,
        "status": run.status,
        "point_id": body.point_id,
        "job_id": job.id,
        "metrics": {},
        "forecasts": [],
    }
