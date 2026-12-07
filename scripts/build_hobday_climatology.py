"""Build the strict 173 x 366 Hobday climatology CSV for Ocean Sentinel.

The source is the public NOC OceanDataStore rendering of NOAA OISSTv2.1
daily climatology. The generated CSV is a local derived artifact and belongs
under the ignored ``.local/`` directory.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import icechunk
import numpy as np
import xarray as xr
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

try:
    import dask
except ModuleNotFoundError:  # Optional: sequential loading still works.
    dask = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.climatology import validate_climatology_csv  # noqa: E402

STAC_BASE = "https://noc-msm-o.s3-ext.jc.rl.ac.uk/oceandatastore/ods-stac/oisst/oisst"
ASSET_BASE = "https://noc-msm-o.s3-ext.jc.rl.ac.uk/oisst"
COORDINATE_TOLERANCE = 1e-9

DATASETS = {
    "1991-2020": "oisst_v2.1_1991_2020_hobday_daily_climatology",
    "1982-2011": "oisst_v2.1_1982_2011_hobday_daily_climatology",
}


def _load_points(
    *,
    database_url: str | None,
    points_json: Path | None,
) -> list[dict[str, Any]]:
    if points_json is not None:
        raw = json.loads(points_json.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("points JSON must contain an array")
        return raw

    if database_url is None:
        load_dotenv(ROOT / ".env")
    url = database_url or os.environ.get("DATABASE_URL")
    if not url:
        raise ValueError("provide --database-url or --points-json")
    engine = create_engine(url)
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """
                SELECT id, latitude, longitude
                FROM monitoring_points
                WHERE kind = 'analysis_cell' AND is_active
                ORDER BY id
                """
            )
        ).mappings()
        return [dict(row) for row in rows]


def _open_climatology(dataset_id: str) -> tuple[xr.Dataset, str]:
    storage = icechunk.s3_storage(
        bucket="oisst",
        prefix=dataset_id,
        region="us-east-1",
        anonymous=True,
        endpoint_url="https://noc-msm-o.s3-ext.jc.rl.ac.uk",
        force_path_style=True,
    )
    repository = icechunk.Repository.open(storage=storage)
    dataset = xr.open_zarr(
        repository.readonly_session(branch="main").store,
        consolidated=False,
    )
    return dataset, str(repository.lookup_branch("main"))


def _nearest_indices(values: xr.DataArray, requested: np.ndarray) -> np.ndarray:
    coordinates = np.asarray(values.values, dtype=float)
    return np.asarray(
        [int(np.argmin(np.abs(coordinates - coordinate))) for coordinate in requested],
        dtype=np.int64,
    )


def _build(
    *,
    points: list[dict[str, Any]],
    dataset_id: str,
    baseline_years: int,
) -> tuple[bytes, dict[str, Any]]:
    if not points:
        raise ValueError("no active analysis cells were found")

    point_ids = np.asarray([int(point["id"]) for point in points], dtype=np.int64)
    requested_lat = np.asarray([float(point["latitude"]) for point in points])
    requested_lon = np.asarray([float(point["longitude"]) for point in points])

    dataset, snapshot_id = _open_climatology(dataset_id)
    if "clim_day" not in dataset.dims or "tos_mean" not in dataset or "tos_p90" not in dataset:
        raise ValueError("climatology dataset does not expose clim_day/tos_mean/tos_p90")
    clim_days = np.asarray(dataset.clim_day.values, dtype=np.int64)
    if not np.array_equal(clim_days, np.arange(1, 367)):
        raise ValueError("climatology dataset must contain clim_day 1..366")

    point_lat_index = _nearest_indices(dataset.latitude, requested_lat)
    point_lon_index = _nearest_indices(dataset.longitude, requested_lon)
    unique_lat_index = np.unique(point_lat_index)
    unique_lon_index = np.unique(point_lon_index)
    subset = dataset[["tos_mean", "tos_p90"]].isel(
        latitude=unique_lat_index,
        longitude=unique_lon_index,
    )
    if dask is not None:
        subset = subset.chunk(
            {
                "clim_day": min(30, subset.sizes["clim_day"]),
                "latitude": len(unique_lat_index),
                "longitude": len(unique_lon_index),
            }
        )
        with dask.config.set(scheduler="threads", num_workers=16):
            subset = subset.load()
    else:
        subset = subset.load()
    actual_lat = np.asarray(subset.latitude.values, dtype=float)[
        np.searchsorted(unique_lat_index, point_lat_index)
    ]
    actual_lon = np.asarray(subset.longitude.values, dtype=float)[
        np.searchsorted(unique_lon_index, point_lon_index)
    ]
    max_lat_offset = float(np.max(np.abs(actual_lat - requested_lat)))
    max_lon_offset = float(np.max(np.abs(actual_lon - requested_lon)))
    if max(max_lat_offset, max_lon_offset) > COORDINATE_TOLERANCE:
        raise ValueError(
            "climatology grid does not contain the active point coordinates: "
            f"lat_offset={max_lat_offset}, lon_offset={max_lon_offset}"
        )

    local_lat_index = np.searchsorted(unique_lat_index, point_lat_index)
    local_lon_index = np.searchsorted(unique_lon_index, point_lon_index)
    mean_sst = np.asarray(subset.tos_mean.values, dtype=float)[
        :, local_lat_index, local_lon_index
    ]
    p90_sst = np.asarray(subset.tos_p90.values, dtype=float)[
        :, local_lat_index, local_lon_index
    ]
    if mean_sst.shape != (366, len(points)) or p90_sst.shape != (366, len(points)):
        raise ValueError("unexpected climatology shape")
    if not np.isfinite(mean_sst).all() or not np.isfinite(p90_sst).all():
        raise ValueError("climatology contains NaN or infinite values at active points")
    if np.any(p90_sst < mean_sst):
        raise ValueError("climatology contains p90_sst < mean_sst")

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        ["point_id", "day_of_year", "mean_sst", "p90_sst", "baseline_years"]
    )
    for point_index, point_id in enumerate(point_ids):
        for day_index, day_of_year in enumerate(clim_days):
            writer.writerow(
                [
                    int(point_id),
                    int(day_of_year),
                    f"{mean_sst[day_index, point_index]:.8f}",
                    f"{p90_sst[day_index, point_index]:.8f}",
                    baseline_years,
                ]
            )
    payload = buffer.getvalue().encode("utf-8")

    validation = validate_climatology_csv(
        payload,
        expected_point_ids=set(int(point_id) for point_id in point_ids),
        expected_days=366,
    )
    manifest = {
        "generated_at": datetime.now(UTC).isoformat(),
        "dataset_id": dataset_id,
        "source_period": "1991-2020" if "1991_2020" in dataset_id else "1982-2011",
        "stac_item_url": f"{STAC_BASE}/{dataset_id}/oisst/{dataset_id}.json",
        "asset_url": f"{ASSET_BASE}/{dataset_id}",
        "source_snapshot_id": snapshot_id,
        "license": "CC0 1.0 Universal; derived from NOAA OISST v2.1",
        "grid": {
            "latitude": [float(dataset.latitude.min()), float(dataset.latitude.max())],
            "longitude": [float(dataset.longitude.min()), float(dataset.longitude.max())],
            "clim_day": [int(clim_days.min()), int(clim_days.max())],
        },
        "requested_points": len(points),
        "max_latitude_offset_deg": max_lat_offset,
        "max_longitude_offset_deg": max_lon_offset,
        "nan_count": 0,
        "min_p90_minus_mean_c": float(np.min(p90_sst - mean_sst)),
        "min_mean_sst_c": float(np.min(mean_sst)),
        "max_mean_sst_c": float(np.max(mean_sst)),
        "min_p90_sst_c": float(np.min(p90_sst)),
        "max_p90_sst_c": float(np.max(p90_sst)),
        "baseline_years": baseline_years,
        "rows": validation["rows"],
        "point_count": validation["point_count"],
        "days_per_point": validation["days_per_point"],
        "is_standard_30y": validation["is_standard_30y"],
        "sha256": hashlib.sha256(payload).hexdigest(),
    }
    return payload, manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dataset",
        choices=sorted(DATASETS),
        default="1991-2020",
    )
    parser.add_argument("--database-url", help="Defaults to DATABASE_URL")
    parser.add_argument("--points-json", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--baseline-years", type=int, default=30)
    args = parser.parse_args()

    dataset_id = DATASETS[args.dataset]
    output = args.output or (
        ROOT / ".local" / "climatology" / f"{dataset_id}_active-points.csv"
    )
    manifest_path = args.manifest or output.with_suffix(".manifest.json")
    points = _load_points(
        database_url=args.database_url,
        points_json=args.points_json,
    )
    payload, manifest = _build(
        points=points,
        dataset_id=dataset_id,
        baseline_years=args.baseline_years,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(payload)
    manifest["output"] = str(output)
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "output": str(output),
                "manifest": str(manifest_path),
                "rows": manifest["rows"],
                "points": manifest["point_count"],
                "sha256": manifest["sha256"],
                "is_standard_30y": manifest["is_standard_30y"],
                "min_p90_minus_mean_c": manifest["min_p90_minus_mean_c"],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
