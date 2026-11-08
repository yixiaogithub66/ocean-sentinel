"""Add source-grounded speaker notes without changing converted slide content.

Run after html-to-pptx conversion and visual audit. The emitted verification
records slide XML identity, editable text, notes, fonts and artifact checksums.
This verifies the document package, not the application or external services.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

from lxml import html
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
DECK_DIR = ROOT / "docs" / "presentation"
DEFAULT_DECK = DECK_DIR / "海温智测-应用系统开发.pptx"
EVIDENCE = {
    1: ["docs/evidence/science.json"],
    2: ["docs/api-contract.md", "docs/media/01-dashboard.png"],
    3: ["docs/architecture.md", "docs/api-contract.md"],
    4: ["docs/database-design.md"],
    5: ["docs/database-design.md", "docs/evidence/science.json"],
    6: ["docs/evidence/science.json", "docs/media/02-forecast.png"],
    7: ["docs/evidence/system-verification.json", "docs/evidence/query-security.json"],
    8: ["docs/evidence/query-benchmark.json"],
    9: ["docs/verification.md", "docs/evidence/backup-restore.json"],
    10: ["README.md", "docs/traceability.md", "docs/verification.md"],
}


def slide_hashes(path: Path) -> dict[str, str]:
    with zipfile.ZipFile(path) as archive:
        return {
            name: hashlib.sha256(archive.read(name)).hexdigest()
            for name in archive.namelist()
            if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)
        }


def extract_notes(path: Path) -> list[str]:
    content = path.read_text(encoding="utf-8")
    sections = re.split(r"(?m)^## (\d{2}｜[^\n]+)\n", content)
    notes = []
    for index in range(1, len(sections), 2):
        heading, body = sections[index : index + 2]
        body = re.split(r"(?m)^## ", body)[0].strip()
        number = int(heading[:2])
        body = re.sub(r"(?m)^```[^\n]*\n?", "", body)
        notes.append(
            f"{heading}\n\n{body}\n\n"
            "证据来源（项目内相对路径）：\n"
            + "\n".join(EVIDENCE[number])
            + "\n\n本页实测记录来自2026-10-26；演示稿于2026-11-08编制。"
        )
    if len(notes) != 10:
        raise ValueError(f"Expected ten source sections, got {len(notes)}")
    return notes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="?", default=DEFAULT_DECK)
    args = parser.parse_args()
    pptx_path = args.path.resolve()
    before = slide_hashes(pptx_path)
    deck = Presentation(pptx_path)
    if len(deck.slides) != 10:
        raise ValueError(f"Expected 10 slides, got {len(deck.slides)}")
    notes = extract_notes(DECK_DIR / "内容与证据.md")
    for slide, text in zip(deck.slides, notes, strict=True):
        slide.notes_slide.notes_text_frame.text = text
    deck.save(pptx_path)
    if slide_hashes(pptx_path) != before:
        raise RuntimeError("Adding notes unexpectedly changed visible slide XML")

    deck = Presentation(pptx_path)
    source_html = pptx_path.with_suffix(".audited.html")
    source_slides = html.fromstring(source_html.read_text(encoding="utf-8")).xpath("//section")
    slide_details = []
    for index, slide in enumerate(deck.slides, 1):
        text_shapes = [shape for shape in slide.shapes if shape.has_text_frame and shape.text.strip()]
        visible_text = "\n".join(shape.text for shape in text_shapes)
        if not visible_text.strip():
            raise ValueError(f"Slide {index} has no editable text")
        if "\ufffd" in visible_text:
            raise ValueError(f"Slide {index} contains replacement characters")
        compact_text = re.sub(r"\s+", "", visible_text)
        missing_text = [
            node.text_content()
            for node in source_slides[index - 1].xpath(".//*[@data-edit-id]")
            if re.sub(r"\s+", "", node.text_content()) not in compact_text
        ]
        if missing_text:
            raise ValueError(f"Slide {index} lost source text: {missing_text}")
        slide_details.append({
            "page": index,
            "editable_text_shapes": len(text_shapes),
            "text_characters": len(visible_text),
            "shape_count": len(slide.shapes),
            "notes_present": bool(slide.notes_slide.notes_text_frame.text),
            "all_source_text_preserved": True,
            "slide_xml_unchanged_after_notes": True,
        })
    with zipfile.ZipFile(pptx_path) as archive:
        font_count = sum(name.startswith("ppt/fonts/") for name in archive.namelist())
    report = {
        "prepared_date": "2026-11-08",
        "application_evidence_date": "2026-10-26",
        "slide_count": len(deck.slides),
        "aspect_ratio": round(deck.slide_width / deck.slide_height, 9),
        "embedded_font_parts": font_count,
        "slides": slide_details,
        "artifacts": {
            item.name: {
                "bytes": item.stat().st_size,
                "sha256": hashlib.sha256(
                    item.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")
                    if item.suffix == ".html" else item.read_bytes()
                ).hexdigest(),
                "hash_normalization": "UTF-8 with LF line endings" if item.suffix == ".html" else "byte-exact",
            }
            for item in [
                pptx_path,
                pptx_path.with_suffix(".html"),
                pptx_path.with_suffix(".audited.html"),
            ] if item.exists()
        },
        "scope": "Document package verification; visual audit is recorded separately.",
    }
    destination = DECK_DIR / "交付核验.json"
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"slides": len(deck.slides), "embedded_font_parts": font_count, "notes": "added", "slide_xml": "unchanged"}))


if __name__ == "__main__":
    main()
