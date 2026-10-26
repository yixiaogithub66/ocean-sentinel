"""Threshold alerts on the latest available analysis for each active grid cell."""

from __future__ import annotations

import operator
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Alert, AlertRule, MonitoringPoint, Observation

OPERATORS = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le}


def rule_matches(value: float | None, *, operator_name: str, threshold: float) -> bool:
    if operator_name not in OPERATORS:
        raise ValueError("不支持的阈值操作符")
    return value is not None and OPERATORS[operator_name](value, threshold)


def evaluate_alerts(session: Session) -> dict[str, Any]:
    """Deduplicate by rule/cell/date; never reset a previously acknowledged alert.

    This evaluates latest data, not a real-time sensor stream and not a marine
    heatwave climatology detector. Rule edits affect future new alert records.
    """
    ranked = (
        select(
            Observation.id.label("id"),
            func.row_number()
            .over(
                partition_by=Observation.point_id,
                order_by=(Observation.observed_on.desc(), Observation.id.desc()),
            )
            .label("rank"),
        )
        .join(MonitoringPoint)
        .where(MonitoringPoint.is_active.is_(True))
        .subquery()
    )
    latest = session.scalars(
        select(Observation).join(ranked, ranked.c.id == Observation.id).where(ranked.c.rank == 1)
    ).all()
    rules = session.scalars(select(AlertRule).where(AlertRule.is_active.is_(True))).all()
    created, evaluated = 0, 0
    for rule in rules:
        for observation in latest:
            evaluated += 1
            value = observation.anomaly if rule.metric == "anomaly" else observation.sst
            if not rule_matches(value, operator_name=rule.operator, threshold=rule.threshold):
                continue
            metric_name = "NOAA 海温异常" if rule.metric == "anomaly" else "海表温度"
            result = session.execute(
                insert(Alert)
                .values(
                    point_id=observation.point_id,
                    rule_id=rule.id,
                    observation_id=observation.id,
                    observed_on=observation.observed_on,
                    severity=rule.severity,
                    status="active",
                    message=f"{observation.observed_on.isoformat()} 网格分析：{metric_name} {value:.2f}°C {rule.operator} 阈值 {rule.threshold:.2f}°C（{rule.name}）",
                    actual_value=value,
                    threshold=rule.threshold,
                )
                .on_conflict_do_nothing(index_elements=[Alert.rule_id, Alert.point_id, Alert.observed_on])
                .returning(Alert.id)
            )
            created += len(result.all())
    session.commit()
    return {"created": created, "evaluated": evaluated}
