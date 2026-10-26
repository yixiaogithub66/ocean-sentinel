"""CLI real-data import. Run before starting the API, or use the UI background job."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.db import SessionLocal  # noqa: E402
from app.services.ocean_data import DEFAULT_BOUNDS, import_noaa  # noqa: E402
from app.services.alerts import evaluate_alerts  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--start", default="2023-01-01")
parser.add_argument("--end", default="2025-12-31")
parser.add_argument("--stride", type=int, default=8)
args = parser.parse_args()
with SessionLocal() as session:
    result = import_noaa(session, start_date=args.start, end_date=args.end, bounds=DEFAULT_BOUNDS, stride=args.stride)
    alerts = evaluate_alerts(session)
print(json.dumps({"import": result, "alerts": alerts}, ensure_ascii=False, default=str))
