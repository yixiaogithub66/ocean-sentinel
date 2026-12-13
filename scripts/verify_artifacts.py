"""Verify report/code provenance independently of Windows/Unix text newlines."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def canonical_hash(path: Path) -> str:
    content = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def main():
    report = json.loads((ROOT / "docs/evidence/report-render.json").read_text(encoding="utf-8"))
    assert canonical_hash(ROOT / report["source"]) == report["source_sha256"], "Report source changed"
    assert canonical_hash(ROOT / report["builder"]) == report["builder_sha256"], "Report builder changed"
    assert hashlib.sha256((ROOT / report["output"]).read_bytes()).hexdigest() == report["pdf_sha256"], "PDF changed"
    science = json.loads((ROOT / "docs/evidence/science.json").read_text(encoding="utf-8"))
    current = science.get("current_implementation_sha256", science["implementation_sha256"])
    for name, checksum in current.items():
        assert canonical_hash(ROOT / "backend" / name) == checksum, f"Science implementation changed: {name}"
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/verify_sql_assets.py")],
        cwd=ROOT,
        check=True,
    )
    print("Report, PDF and scientific implementation checksums verified.")


if __name__ == "__main__":
    main()
