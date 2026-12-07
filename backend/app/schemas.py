from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Role = Literal["admin", "analyst", "viewer"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LoginRequest(StrictModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class UserCreate(StrictModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=10, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)
    role: Role = "viewer"


class UserUpdate(StrictModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    password: str | None = Field(default=None, min_length=10, max_length=128)
    role: Role | None = None
    is_active: bool | None = None


class PointCreate(StrictModel):
    area_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=120)
    code: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    kind: Literal["analysis_cell", "physical_station"] = "analysis_cell"
    is_active: bool = True


class PointUpdate(StrictModel):
    area_id: int | None = Field(default=None, gt=0)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    is_active: bool | None = None


class RuleCreate(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    metric: Literal["sst", "anomaly"]
    operator: Literal[">", ">=", "<", "<="]
    threshold: float = Field(ge=-50, le=60, allow_inf_nan=False)
    severity: Literal["info", "warning", "critical"] = "warning"
    is_active: bool = True


class RuleUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    metric: Literal["sst", "anomaly"] | None = None
    operator: Literal[">", ">=", "<", "<="] | None = None
    threshold: float | None = Field(default=None, ge=-50, le=60, allow_inf_nan=False)
    severity: Literal["info", "warning", "critical"] | None = None
    is_active: bool | None = None


class Bounds(StrictModel):
    west: float = Field(default=105, ge=-180, le=180, allow_inf_nan=False)
    east: float = Field(default=135, ge=-180, le=180, allow_inf_nan=False)
    south: float = Field(default=5, ge=-90, le=90, allow_inf_nan=False)
    north: float = Field(default=40, ge=-90, le=90, allow_inf_nan=False)

    @model_validator(mode="after")
    def ordered(self) -> "Bounds":
        if self.west >= self.east or self.south >= self.north:
            raise ValueError("经纬度范围必须从西向东、从南向北递增")
        if self.east - self.west > 60 or self.north - self.south > 60:
            raise ValueError("单次导入范围各边不得超过60度")
        return self


class ImportRequest(StrictModel):
    start_date: date
    end_date: date
    stride: int = Field(default=8, ge=1, le=80)
    bounds: Bounds = Field(default_factory=Bounds)

    @model_validator(mode="after")
    def ordered(self) -> "ImportRequest":
        if self.start_date > self.end_date:
            raise ValueError("开始日期不得晚于结束日期")
        if self.start_date < date(1981, 9, 1) or self.end_date > date.today():
            raise ValueError("日期须位于NOAA OISST覆盖范围且不得晚于今天")
        return self


class IncrementalSyncRequest(StrictModel):
    through_date: date | None = None
    stride: int = Field(default=8, ge=1, le=80)
    bounds: Bounds = Field(default_factory=Bounds)

    @model_validator(mode="after")
    def valid_through_date(self) -> "IncrementalSyncRequest":
        if self.through_date is not None and not (
            date(1981, 9, 1) <= self.through_date <= date.today()
        ):
            raise ValueError("同步截止日必须位于NOAA OISST覆盖范围且不得晚于今天")
        return self


class IncrementalRefetchRequest(StrictModel):
    target_date: date
    stride: int = Field(default=8, ge=1, le=80)
    bounds: Bounds = Field(default_factory=Bounds)

    @model_validator(mode="after")
    def valid_target_date(self) -> "IncrementalRefetchRequest":
        if not (date(1981, 9, 1) <= self.target_date <= date.today()):
            raise ValueError("复核日期必须位于NOAA OISST覆盖范围且不得晚于今天")
        return self


class ForecastRequest(StrictModel):
    point_id: int = Field(gt=0)
    horizon: int = Field(default=3, ge=1, le=3)


class ForecastEvalRequest(StrictModel):
    horizon: int = Field(default=3, ge=1, le=3)


class MHWEvaluateRequest(StrictModel):
    baseline_id: int | None = Field(default=None, gt=0)
