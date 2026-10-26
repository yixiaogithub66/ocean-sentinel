"""Download reproducible NOAA data without requiring a running PostgreSQL server."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ocean_data import DEFAULT_BOUNDS, fetch_noaa


def main() -> None:
    parser = argparse.ArgumentParser(description="NOAA OISST v2.1 final spatial subset downloader")
    parser.add_argument("--start", default="2023-01-01")
    parser.add_argument("--end", default="2025-12-31")
    parser.add_argument("--stride", type=int, default=8)
    parser.add_argument("--west", type=float, default=DEFAULT_BOUNDS["west"])
    parser.add_argument("--east", type=float, default=DEFAULT_BOUNDS["east"])
    parser.add_argument("--south", type=float, default=DEFAULT_BOUNDS["south"])
    parser.add_argument("--north", type=float, default=DEFAULT_BOUNDS["north"])
    args = parser.parse_args()
    files = fetch_noaa(
        start_date=args.start,
        end_date=args.end,
        stride=args.stride,
        bounds={key: getattr(args, key) for key in DEFAULT_BOUNDS},
    )
    for item in files:
        print(
            json.dumps(
                {key: item[key] for key in ("filename", "sha256", "bytes", "counts", "fetched_at")},
                ensure_ascii=False,
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
