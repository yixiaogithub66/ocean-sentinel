"""NOAA OISST v2.1 acquisition and transactional, provenance-preserving import.

The downloaded values are Level-4 gridded analyses, never station measurements.
The CSV cache and its SHA-256 manifest live outside version control.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import DataSource, ImportRun, MonitoringPoint, Observation, SeaArea

ROOT = Path(__file__).resolve().parents[3]
CACHE_DIR = ROOT / "data" / "raw"
DATASET_ID = "ncdcOisst21Agg"
SOURCE_CODE = "noaa-oisst-v2.1-final"
ERDDAP_URL = f"https://coastwatch.pfeg.noaa.gov/erddap/griddap/{DATASET_ID}.csv"
METADATA_URL = f"https://coastwatch.pfeg.noaa.gov/erddap/info/{DATASET_ID}/index.json"
DEFAULT_BOUNDS = {"west": 105.0, "east": 135.0, "south": 5.0, "north": 40.0}
MAX_CELLS = 1000
MAX_ROWS = 1_500_000
MAX_DOWNLOAD_BYTES = 120_000_000


@dataclass(frozen=True)
class ParsedCell:
    observed_on: date
    latitude: float
    longitude: float
    sst: float
    anomaly: float | None


def normalize_request(
    start_date: date | str,
    end_date: date | str,
    bounds: Mapping[str, float],
    stride: int,
) -> tuple[date, date, dict[str, float], tuple[float, float, float, float]]:
    """Validate requests and snap *inwards* to native 0.25-degree grid centres."""
    start = date.fromisoformat(start_date) if isinstance(start_date, str) else start_date
    end = date.fromisoformat(end_date) if isinstance(end_date, str) else end_date
    if start < date(1981, 9, 1) or end < start or end >= datetime.now(UTC).date():
        raise ValueError("日期范围必须在 1981-09-01 至昨日之间，且结束日期不早于开始日期")
    if isinstance(stride, bool) or not isinstance(stride, int) or not 1 <= stride <= 80:
        raise ValueError("stride 必须为 1 至 80 的整数")
    try:
        box = {key: float(bounds[key]) for key in DEFAULT_BOUNDS}
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("bounds 必须包含 west/east/south/north 四个数值") from exc
    if not all(math.isfinite(value) for value in box.values()):
        raise ValueError("空间边界必须为有限数值")
    if not (0 <= box["west"] < box["east"] <= 180 and -89.875 <= box["south"] < box["north"] <= 89.875):
        raise ValueError("本导入器支持 0–180°E、不跨日期变更线的空间范围")
    west = math.ceil((box["west"] - 0.125) * 4) / 4 + 0.125
    east = math.floor((box["east"] - 0.125) * 4) / 4 + 0.125
    south = math.ceil((box["south"] - 0.125) * 4) / 4 + 0.125
    north = math.floor((box["north"] - 0.125) * 4) / 4 + 0.125
    if west > east or south > north:
        raise ValueError("范围内没有 NOAA 原生网格中心")
    cells = (int((east - west) * 4) // stride + 1) * (int((north - south) * 4) // stride + 1)
    if cells > MAX_CELLS or cells * ((end - start).days + 1) > MAX_ROWS:
        raise ValueError("请求超过本地演示规模限制（1000 网格、150 万行）；请增加 stride 或缩小范围")
    return start, end, box, (west, east, south, north)


def build_erddap_url(start: date, end: date, snapped: tuple[float, float, float, float], stride: int) -> str:
    west, east, south, north = snapped
    axes = f"[({start.isoformat()}T12:00:00Z):1:({end.isoformat()}T12:00:00Z)][(0.0):1:(0.0)][({south}):{stride}:({north})][({west}):{stride}:({east})]"
    # Encoding [] is necessary for clients/proxies that otherwise interpret them.
    query = quote(f"sst{axes},anom{axes}", safe=",():.")
    return f"{ERDDAP_URL}?{query}"


def year_chunks(start: date, end: date) -> Iterator[tuple[date, date]]:
    current = start
    while current <= end:
        stop = min(date(current.year, 12, 31), end)
        yield current, stop
        current = date(current.year + 1, 1, 1)


def _download_bytes(url: str, *, max_bytes: int = MAX_DOWNLOAD_BYTES) -> tuple[bytes, dict[str, str]]:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            request = Request(
                url, headers={"User-Agent": "OceanSentinel/1.0 (academic local ocean-data application)"}
            )
            with urlopen(request, timeout=180) as response:
                content = response.read(max_bytes + 1)
                if len(content) > max_bytes:
                    raise ValueError("NOAA 响应超过本地下载上限")
                return content, {
                    key.lower(): value
                    for key, value in response.headers.items()
                    if key.lower() in {"content-type", "last-modified", "etag", "erddap-server"}
                }
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2**attempt)
    raise RuntimeError(f"NOAA 下载失败（已重试 3 次）：{last_error}") from last_error


def parse_noaa_csv(
    content: bytes, *, start: date, end: date, bounds: Mapping[str, float]
) -> tuple[list[ParsedCell], dict[str, int]]:
    """Read ERDDAP CSV names + units; exclude land/missing cells explicitly.

    quality_flag later denotes these range checks, not a provider QC measurement.
    Malformed data fail the whole import; missing SST is the expected land mask.
    """
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
    required = {"time", "latitude", "longitude", "sst", "anom"}
    if reader.fieldnames is None or not required.issubset(reader.fieldnames):
        raise ValueError("NOAA CSV 缺少 time/latitude/longitude/sst/anom 列")
    units = next(reader, None)
    if (
        not units
        or units.get("time") != "UTC"
        or units.get("sst") != "degree_C"
        or units.get("anom") != "degree_C"
    ):
        raise ValueError("NOAA CSV 单位或时间格式与 OISST 契约不符")
    counts = {
        "raw_rows": 0,
        "valid_rows": 0,
        "missing_sst_rows": 0,
        "missing_anomaly_rows": 0,
        "invalid_rows": 0,
        "outside_time_rows": 0,
    }
    records: list[ParsedCell] = []
    seen: set[tuple[date, float, float]] = set()
    for raw in reader:
        counts["raw_rows"] += 1
        if counts["raw_rows"] > MAX_ROWS:
            raise ValueError("NOAA 行数超过限制")
        try:
            day = datetime.fromisoformat(raw["time"].replace("Z", "+00:00")).date()
            lat, lon, sst = float(raw["latitude"]), float(raw["longitude"]), float(raw["sst"])
            anomaly = float(raw["anom"])
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"NOAA CSV 第 {counts['raw_rows'] + 2} 行格式无效") from exc
        if not (bounds["south"] <= lat <= bounds["north"] and bounds["west"] <= lon <= bounds["east"]):
            raise ValueError("NOAA 返回了请求空间范围之外的数据")
        if not start <= day <= end:
            # ERDDAP uses the closest available time coordinate at endpoints.
            # Preserve response bytes, but never import this out-of-range padding.
            counts["outside_time_rows"] += 1
            continue
        if not math.isfinite(sst) or sst == -9.99:
            counts["missing_sst_rows"] += 1
            continue
        if not -3 <= sst <= 45:
            counts["invalid_rows"] += 1
            continue
        if not math.isfinite(anomaly) or anomaly == -9.99:
            counts["missing_anomaly_rows"] += 1
            anomaly_value = None
        elif not -12 <= anomaly <= 12:
            counts["invalid_rows"] += 1
            continue
        else:
            anomaly_value = anomaly
        key = (day, lat, lon)
        if key in seen:
            raise ValueError("NOAA CSV 含重复日期/坐标；拒绝不明确的数据")
        seen.add(key)
        records.append(ParsedCell(day, lat, lon, sst, anomaly_value))
    counts["valid_rows"] = len(records)
    if not records:
        raise ValueError("NOAA 返回范围内无有效海洋网格；不会生成替代观测")
    return records, counts


def _psl_gap_csv(
    first: date, last: date, snapped: tuple[float, float, float, float], stride: int, directory: Path
) -> tuple[bytes, list[dict[str, Any]]]:
    """Retrieve actual missing dates from NOAA PSL; retain original NetCDF bytes."""
    import numpy as np
    from scipy.io import netcdf_file

    west, east, south, north = snapped
    artifacts: list[dict[str, Any]] = []
    arrays: list[tuple[Any, Any, Any, Any]] = []
    for statistic in ("mean", "anom"):
        variable = "sst" if statistic == "mean" else "anom"
        url = (
            f"https://psl.noaa.gov/thredds/ncss/grid/Datasets/noaa.oisst.v2.highres/sst.day.{statistic}.{first.year}.nc?"
            + urlencode(
                {
                    "var": variable,
                    "north": north,
                    "west": west,
                    "east": east,
                    "south": south,
                    "horizStride": stride,
                    "time_start": f"{first.isoformat()}T00:00:00Z",
                    "time_end": f"{last.isoformat()}T00:00:00Z",
                    "timeStride": 1,
                    "accept": "netcdf3",
                }
            )
        )
        name = (
            f"psl_{statistic}_{first:%Y%m%d}_{last:%Y%m%d}_{hashlib.sha256(url.encode()).hexdigest()[:12]}.nc"
        )
        path = directory / name
        sidecar = path.with_suffix(".manifest.json")
        saved = json.loads(sidecar.read_text(encoding="utf-8")) if sidecar.exists() else {}
        payload = path.read_bytes() if path.exists() else b""
        if (
            not payload
            or saved.get("url") != url
            or saved.get("sha256") != hashlib.sha256(payload).hexdigest()
        ):
            payload, headers = _download_bytes(url)
            saved = {
                "filename": name,
                "url": url,
                "sha256": hashlib.sha256(payload).hexdigest(),
                "bytes": len(payload),
                "fetched_at": datetime.now(UTC).isoformat(),
                "response_headers": headers,
                "provider": "NOAA PSL mirror of NOAA NCEI OISST v2.1",
                "statistic": statistic,
            }
            # Validate NetCDF before storing; HTML error responses never become data.
            with netcdf_file(io.BytesIO(payload), "r", mmap=False):
                pass
            path.write_bytes(payload)
            sidecar.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
        with netcdf_file(io.BytesIO(payload), "r", mmap=False) as nc:
            version = getattr(nc, "version", b"").decode()
            description = getattr(nc, "comment", b"").decode()
            variable_units = getattr(nc.variables[variable], "units", b"").decode()
            if (
                version != "Version 2.1"
                or "1971-2000 OI.v2 SST" not in description
                or variable_units != "degC"
            ):
                raise ValueError("NOAA PSL 产品版本、异常气候态基准或温度单位与 OISST v2.1 契约不一致")
            time_variable = nc.variables["time"]
            units = time_variable.units.decode()
            if not units.startswith("days since 1800-01-01"):
                raise ValueError("NOAA PSL 时间单位发生变化，拒绝推测")
            times = [date(1800, 1, 1) + timedelta(days=float(value)) for value in time_variable.data]
            lats, lons = nc.variables["lat"].data.copy(), nc.variables["lon"].data.copy()
            if not np.array_equal(lats, np.arange(south, north + 0.001, stride * 0.25)) or not np.array_equal(
                lons, np.arange(west, east + 0.001, stride * 0.25)
            ):
                raise ValueError("NOAA PSL 返回格心与请求的原生抽样网格不一致")
            values = np.asarray(nc.variables[variable].data, dtype=float).copy()
            arrays.append((times, lats, lons, values))
        artifacts.append(saved)
    if (
        arrays[0][0] != arrays[1][0]
        or not np.array_equal(arrays[0][1], arrays[1][1])
        or not np.array_equal(arrays[0][2], arrays[1][2])
    ):
        raise ValueError("NOAA PSL 海温与异常网格/日期不一致")
    times, lats, lons, sst = arrays[0]
    anomalies = arrays[1][3]
    if times != [first + timedelta(days=index) for index in range((last - first).days + 1)]:
        raise ValueError("NOAA PSL 未返回完整的真实缺日数据")
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["time", "zlev", "latitude", "longitude", "sst", "anom"])
    writer.writerow(["UTC", "m", "degrees_north", "degrees_east", "degree_C", "degree_C"])
    for ti, day in enumerate(times):
        for yi, lat in enumerate(lats):
            for xi, lon in enumerate(lons):
                value, anomaly = float(sst[ti, yi, xi]), float(anomalies[ti, yi, xi])
                writer.writerow(
                    [
                        f"{day.isoformat()}T12:00:00Z",
                        0,
                        float(lat),
                        float(lon),
                        "NaN" if abs(value) > 1e20 else value,
                        "NaN" if abs(anomaly) > 1e20 else anomaly,
                    ]
                )
    return output.getvalue().encode(), artifacts


def _complete_dates(
    payload: bytes,
    *,
    first: date,
    last: date,
    box: Mapping[str, float],
    snapped: tuple[float, float, float, float],
    stride: int,
    directory: Path,
    filename: str,
) -> tuple[bytes, list[dict[str, Any]], list[str], dict[str, int]]:
    records, original_counts = parse_noaa_csv(payload, start=first, end=last, bounds=box)
    available = {cell.observed_on for cell in records}
    missing = [
        first + timedelta(days=index)
        for index in range((last - first).days + 1)
        if first + timedelta(days=index) not in available
    ]
    artifacts = []
    patches = []
    index = 0
    while index < len(missing):
        gap_first = gap_last = missing[index]
        while index + 1 < len(missing) and missing[index + 1] == gap_last + timedelta(days=1):
            index += 1
            gap_last = missing[index]
        patch, provenance = _psl_gap_csv(gap_first, gap_last, snapped, stride, directory)
        patches.append(patch)
        artifacts.extend(provenance)
        index += 1
    if not missing and original_counts["outside_time_rows"] == 0:
        return payload, artifacts, [], original_counts
    # Keep exact ERDDAP response as an additional, independently checksummed artifact.
    raw_name = filename.replace(".csv", ".erddap.csv")
    (directory / raw_name).write_bytes(payload)
    artifacts.insert(
        0,
        {
            "filename": raw_name,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "bytes": len(payload),
            "provider": "NOAA CoastWatch ERDDAP exact response",
        },
    )
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["time", "zlev", "latitude", "longitude", "sst", "anom"])
    writer.writerow(["UTC", "m", "degrees_north", "degrees_east", "degree_C", "degree_C"])
    for content in (payload, *patches):
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
        next(reader)
        for row in reader:
            if first.isoformat() <= row["time"][:10] <= last.isoformat():
                writer.writerow(
                    [row[key] for key in ("time", "zlev", "latitude", "longitude", "sst", "anom")]
                )
    merged = output.getvalue().encode()
    complete, _ = parse_noaa_csv(merged, start=first, end=last, bounds=box)
    if len({cell.observed_on for cell in complete}) != (last - first).days + 1:
        raise ValueError("官方镜像补取后仍有缺日；不会插值或生成观测")
    return merged, artifacts, [day.isoformat() for day in missing], original_counts


def fetch_noaa(
    *,
    start_date: date | str,
    end_date: date | str,
    bounds: Mapping[str, float] = DEFAULT_BOUNDS,
    stride: int = 8,
    cache_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Acquire exact server response bytes with resumable annual cache files."""
    start, end, box, snapped = normalize_request(start_date, end_date, bounds, stride)
    directory = cache_dir or CACHE_DIR
    directory.mkdir(parents=True, exist_ok=True)
    manifests: list[dict[str, Any]] = []
    for first, last in year_chunks(start, end):
        url = build_erddap_url(first, last, snapped, stride)
        request_hash = hashlib.sha256(url.encode()).hexdigest()[:12]
        filename = f"oisst_v21_{first:%Y%m%d}_{last:%Y%m%d}_{request_hash}.csv"
        path = directory / filename
        manifest_path = path.with_suffix(".manifest.json")
        manifest: dict[str, Any] | None = None
        if path.exists() and manifest_path.exists():
            saved = json.loads(manifest_path.read_text(encoding="utf-8"))
            if saved.get("url") == url and hashlib.sha256(path.read_bytes()).hexdigest() == saved.get(
                "sha256"
            ):
                manifest = saved
        if manifest is None:
            # Select a date slice from a verified same-grid larger local response.
            # Its original source URL/hash stay intact in the provenance record.
            for candidate in sorted(directory.glob("oisst_v21_*.manifest.json")):
                saved = json.loads(candidate.read_text(encoding="utf-8"))
                if (
                    saved.get("bounds") != box
                    or saved.get("stride") != stride
                    or saved.get("source_code") != SOURCE_CODE
                ):
                    continue
                if not (
                    saved.get("start_date", "9999")
                    <= first.isoformat()
                    <= last.isoformat()
                    <= saved.get("end_date", "0000")
                ):
                    continue
                original_path = directory / saved.get("filename", "")
                if not original_path.is_file() or hashlib.sha256(
                    original_path.read_bytes()
                ).hexdigest() != saved.get("sha256"):
                    continue
                _, slice_counts = parse_noaa_csv(
                    original_path.read_bytes(), start=first, end=last, bounds=box
                )
                manifest = {
                    **saved,
                    "start_date": first.isoformat(),
                    "end_date": last.isoformat(),
                    "counts": slice_counts,
                    "cache_selection": {
                        "original_start_date": saved["start_date"],
                        "original_end_date": saved["end_date"],
                        "requested_url": url,
                        "selection": "date filtering from verified same-bounds same-stride source cache; original file/hash/URL unchanged",
                    },
                }
                path = original_path
                break
        if manifest is None:
            payload, headers = _download_bytes(url)
            payload, artifacts, repaired_dates, original_counts = _complete_dates(
                payload,
                first=first,
                last=last,
                box=box,
                snapped=snapped,
                stride=stride,
                directory=directory,
                filename=filename,
            )
            _, counts = parse_noaa_csv(payload, start=first, end=last, bounds=box)
            manifest = {
                "dataset_id": DATASET_ID,
                "source_code": SOURCE_CODE,
                "product": "NOAA OISST v2.1 final; 0.25-degree Level-4 gridded analysis",
                "point_kind": "analysis_cell",
                "url": url,
                "metadata_url": METADATA_URL,
                "fetched_at": datetime.now(UTC).isoformat(),
                "sha256": hashlib.sha256(payload).hexdigest(),
                "bytes": len(payload),
                "filename": filename,
                "start_date": first.isoformat(),
                "end_date": last.isoformat(),
                "bounds": box,
                "native_resolution_degrees": 0.25,
                "stride": stride,
                "sample_spacing_degrees": stride * 0.25,
                "snapped_request_centres": list(snapped),
                "units": {"sst": "degree_C", "anomaly": "degree_C"},
                "response_headers": headers,
                "quality_checks": "SST [-3,45]°C, anomaly [-12,12]°C, NaN/-9.99 masked, date/bounds checked; not a provider QC flag",
                "counts": counts,
                "erddap_response_counts": original_counts,
                "mirror_retrieved_dates": repaired_dates,
                "source_artifacts": artifacts,
                "transformations": "exact ERDDAP CSV unless padded/missing dates; then remove out-of-request endpoint dates and merge real NOAA PSL NetCDF values for missing dates; no interpolation or synthetic values",
            }
            temporary = path.with_suffix(".part")
            temporary.write_bytes(payload)
            temporary.replace(path)
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        manifests.append({**manifest, "local_path": str(path.resolve())})
    metadata_path = directory / f"{DATASET_ID}.metadata.json"
    if not metadata_path.exists():
        try:
            metadata_bytes, _ = _download_bytes(METADATA_URL, max_bytes=2_000_000)
            json.loads(metadata_bytes)
            metadata_path.write_bytes(metadata_bytes)
        except (RuntimeError, ValueError):
            # A metadata outage must not invalidate already verified science data.
            pass
    return manifests


AREA_DEFINITIONS = {
    "bohai": ("渤海邻域", "教学展示用经纬度分区：37°N以北且123°E以西；不是法定海域边界"),
    "yellow": ("黄海邻域", "教学展示用经纬度分区：32–37°N及北部相邻网格；不是法定海域边界"),
    "east_china": ("东海邻域", "教学展示用经纬度分区：23–32°N；不是法定海域边界"),
    "south_china": ("南海邻域", "教学展示用经纬度分区：23°N以南；包含邻近外海网格，不是法定海域边界"),
}


def area_code(latitude: float, longitude: float) -> str:
    if latitude >= 37 and longitude < 123:
        return "bohai"
    if latitude >= 32:
        return "yellow"
    if latitude >= 23:
        return "east_china"
    return "south_china"


def _ensure_source(session: Session) -> DataSource:
    session.execute(
        insert(DataSource)
        .values(
            code=SOURCE_CODE,
            name="NOAA OISST v2.1 日海温网格分析（最终版）",
            url=ERDDAP_URL,
            description="NOAA NCEI 多源融合 0.25° Level-4 网格分析，非物理测站。异常量由提供方给出，参考 1971–2000 OI.v2 气候态。空间抽样不代表全部中国近海。",
            license="NOAA public data; cite NCEI OISST v2.1 DOI 10.25921/RE9P-PT57; provided without warranty",
        )
        .on_conflict_do_nothing(index_elements=[DataSource.code])
    )
    return session.scalars(select(DataSource).where(DataSource.code == SOURCE_CODE)).one()


def import_noaa(
    session: Session,
    *,
    start_date: date | str,
    end_date: date | str,
    bounds: Mapping[str, float],
    stride: int = 8,
    run_id: int | None = None,
) -> dict[str, Any]:
    """Download then atomically insert a batch; repeated imports preserve originals."""
    start, end, box, _ = normalize_request(start_date, end_date, bounds, stride)
    source = _ensure_source(session)
    run = session.get(ImportRun, run_id) if run_id is not None else None
    if run_id is not None and (run is None or run.status != "pending"):
        raise ValueError("只能执行存在且处于 pending 状态的导入任务")
    if run is None:
        run = ImportRun(source_id=source.id, start_date=start, end_date=end, bounds=box, stride=stride)
        session.add(run)
    run.status, run.source_id = "running", source.id
    session.commit()
    persistent_run_id, source_id = run.id, source.id
    try:
        manifests = fetch_noaa(start_date=start, end_date=end, bounds=box, stride=stride)
        # Transactional advisory lock serializes overlapping imports without a process-local lock.
        from sqlalchemy import text

        session.execute(text("SELECT pg_advisory_xact_lock(72498121)"))
        for code, (name, description) in AREA_DEFINITIONS.items():
            session.execute(
                insert(SeaArea)
                .values(code=code, name=name, description=description)
                .on_conflict_do_nothing(index_elements=[SeaArea.code])
            )
        areas = {area.code: area.id for area in session.scalars(select(SeaArea)).all()}
        inserted, skipped, all_valid = 0, 0, 0
        for manifest in manifests:
            payload = Path(manifest["local_path"]).read_bytes()
            if hashlib.sha256(payload).hexdigest() != manifest["sha256"]:
                raise ValueError("NOAA 缓存校验和不一致；导入已撤销")
            records, counts = parse_noaa_csv(
                payload,
                start=date.fromisoformat(manifest["start_date"]),
                end=date.fromisoformat(manifest["end_date"]),
                bounds=box,
            )
            coordinates = sorted({(cell.latitude, cell.longitude) for cell in records})
            for lat, lon in coordinates:
                session.execute(
                    insert(MonitoringPoint)
                    .values(
                        code=f"OISST_{lat:.3f}N_{lon:.3f}E",
                        name=f"网格 {lat:.3f}°N {lon:.3f}°E",
                        latitude=lat,
                        longitude=lon,
                        kind="analysis_cell",
                        is_active=True,
                        area_id=areas[area_code(lat, lon)],
                    )
                    .on_conflict_do_nothing(
                        index_elements=[
                            MonitoringPoint.latitude,
                            MonitoringPoint.longitude,
                            MonitoringPoint.kind,
                        ]
                    )
                )
            point_ids = {
                (point.latitude, point.longitude): point.id
                for point in session.scalars(
                    select(MonitoringPoint).where(MonitoringPoint.kind == "analysis_cell")
                ).all()
            }
            all_valid += len(records)
            for offset in range(0, len(records), 2000):
                batch = [
                    {
                        "point_id": point_ids[(cell.latitude, cell.longitude)],
                        "source_id": source_id,
                        "import_run_id": persistent_run_id,
                        "observed_on": cell.observed_on,
                        "sst": cell.sst,
                        "anomaly": cell.anomaly,
                        "quality_flag": "provider_analysis_range_checked",
                    }
                    for cell in records[offset : offset + 2000]
                ]
                result = session.execute(
                    insert(Observation)
                    .values(batch)
                    .on_conflict_do_nothing(
                        index_elements=[Observation.point_id, Observation.observed_on, Observation.source_id]
                    )
                    .returning(Observation.id)
                )
                count = len(result.all())
                inserted += count
                skipped += len(batch) - count
            skipped += counts["missing_sst_rows"] + counts["invalid_rows"]
        run = session.get(ImportRun, persistent_run_id)
        assert run is not None
        run.status, run.finished_at = "completed", datetime.now(UTC)
        run.records_imported, run.records_skipped = inserted, skipped
        # Do not expose machine-local paths through the API provenance record.
        run.provenance = {
            "files": [
                {key: value for key, value in item.items() if key != "local_path"} for item in manifests
            ],
            "valid_rows": all_valid,
            "duplicate_rows": all_valid - inserted,
            "point_kind": "analysis_cell",
            "transaction": "all observation and point writes atomic; on conflict preserve original provenance",
        }
        session.commit()
        return {
            "id": persistent_run_id,
            "run_id": persistent_run_id,
            "status": "completed",
            "records_imported": inserted,
            "records_skipped": skipped,
            "files": len(manifests),
        }
    except Exception as exc:
        session.rollback()
        run = session.get(ImportRun, persistent_run_id)
        if run is not None:
            run.status, run.error_message, run.finished_at = "failed", str(exc)[:2000], datetime.now(UTC)
            session.commit()
        raise
