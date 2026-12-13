"""Catch stale SQL deliveries in the normal test suite without a database."""

import subprocess
import sys
from pathlib import Path


def test_sql_deliveries_match_current_migrations() -> None:
    root = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [sys.executable, str(root / "scripts/verify_sql_assets.py")],
        cwd=root,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, (result.stdout + result.stderr).decode("utf-8", errors="replace")
