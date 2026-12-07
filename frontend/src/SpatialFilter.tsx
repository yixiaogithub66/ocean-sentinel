import { useEffect, useId, useState, type FormEvent } from "react";
import { AlertCircle, Filter, X } from "./icons";
import { Field, number } from "./components";
import type { SpatialFilter as SpatialFilterValue } from "./types";

export const SPATIAL_DISTANCE_METHOD = "ocean_haversine_km";
export const SPATIAL_DISTANCE_DETAIL =
  "WGS84 平均地球半径的球面大圆距离，非 PostGIS";

export function spatialFilterLabel(filter: SpatialFilterValue): string {
  return `中心 ${number(filter.center_lat, 4)}°，${number(filter.center_lon, 4)}° · 半径 ${number(filter.radius_km, 1)} km`;
}

export default function SpatialFilterForm({
  value,
  onApply,
  onClear,
  disabled = false,
}: {
  value: SpatialFilterValue | null;
  onApply: (filter: SpatialFilterValue) => void;
  onClear: () => void;
  disabled?: boolean;
}) {
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [radius, setRadius] = useState("");
  const [validationError, setValidationError] = useState("");
  const errorId = useId();

  useEffect(() => {
    setLatitude(value == null ? "" : String(value.center_lat));
    setLongitude(value == null ? "" : String(value.center_lon));
    setRadius(value == null ? "" : String(value.radius_km));
    setValidationError("");
  }, [value]);

  function change(setter: (next: string) => void, next: string) {
    setter(next);
    setValidationError("");
  }

  function validate(): SpatialFilterValue | string {
    const values = [latitude, longitude, radius].map((item) => item.trim());
    const provided = values.filter(Boolean).length;
    if (provided === 0) {
      return "请输入中心纬度、中心经度和半径后再应用空间筛选。";
    }
    if (provided < 3) {
      return "中心纬度、中心经度和半径必须同时填写。";
    }
    const [centerLat, centerLon, radiusKm] = values.map(Number);
    if (![centerLat, centerLon, radiusKm].every(Number.isFinite)) {
      return "中心纬度、中心经度和半径必须为有效数字。";
    }
    if (centerLat < -90 || centerLat > 90) {
      return "中心纬度必须在 -90 至 90 度之间。";
    }
    if (centerLon < -180 || centerLon > 180) {
      return "中心经度必须在 -180 至 180 度之间。";
    }
    if (radiusKm <= 0 || radiusKm > 20_000) {
      return "半径必须大于 0 且不超过 20000 公里。";
    }
    return {
      center_lat: centerLat,
      center_lon: centerLon,
      radius_km: radiusKm,
    };
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const result = validate();
    if (typeof result === "string") {
      setValidationError(result);
      return;
    }
    setValidationError("");
    onApply(result);
  }

  function clear() {
    setLatitude("");
    setLongitude("");
    setRadius("");
    setValidationError("");
    onClear();
  }

  const hasDraft = Boolean(latitude || longitude || radius || validationError);

  return (
    <form
      className="form-stack"
      aria-label="空间半径筛选"
      noValidate
      onSubmit={submit}
    >
      <div className="form-row">
        <Field label="中心纬度 / °" hint="WGS84，范围 -90 至 90">
          <input
            type="number"
            inputMode="decimal"
            min={-90}
            max={90}
            step="0.0001"
            value={latitude}
            disabled={disabled}
            aria-invalid={Boolean(validationError)}
            aria-describedby={validationError ? errorId : undefined}
            onChange={(event) => change(setLatitude, event.target.value)}
          />
        </Field>
        <Field label="中心经度 / °" hint="WGS84，范围 -180 至 180">
          <input
            type="number"
            inputMode="decimal"
            min={-180}
            max={180}
            step="0.0001"
            value={longitude}
            disabled={disabled}
            aria-invalid={Boolean(validationError)}
            aria-describedby={validationError ? errorId : undefined}
            onChange={(event) => change(setLongitude, event.target.value)}
          />
        </Field>
        <Field label="半径 / km" hint="大于 0，且不超过 20000">
          <input
            type="number"
            inputMode="decimal"
            min={0}
            max={20_000}
            step="0.1"
            value={radius}
            disabled={disabled}
            aria-invalid={Boolean(validationError)}
            aria-describedby={validationError ? errorId : undefined}
            onChange={(event) => change(setRadius, event.target.value)}
          />
        </Field>
      </div>
      <div className="modal-actions">
        <button
          type="button"
          className="button secondary"
          disabled={disabled || (!value && !hasDraft)}
          onClick={clear}
        >
          <X size={16} aria-hidden="true" />
          清除空间筛选
        </button>
        <button type="submit" className="button primary" disabled={disabled}>
          <Filter size={16} aria-hidden="true" />
          应用空间筛选
        </button>
      </div>
      {validationError && (
        <div className="notice notice-error" role="alert">
          <AlertCircle size={19} aria-hidden="true" />
          <div>
            <strong>空间筛选条件有误</strong>
            <p id={errorId}>{validationError}</p>
          </div>
        </div>
      )}
      <p className="caption-2 muted">
        {value
          ? `当前空间筛选：${spatialFilterLabel(value)}。`
          : "尚未应用空间半径筛选。"}{" "}
        距离口径：<span className="mono">{SPATIAL_DISTANCE_METHOD}</span>（
        {SPATIAL_DISTANCE_DETAIL}）。
      </p>
    </form>
  );
}
