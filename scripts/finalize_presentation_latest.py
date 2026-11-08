"""Add evidence notes to the audited latest deck, then verify package fidelity.

Run only after the html-to-pptx page audit. Does not change visible slide XML.
"""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from pathlib import Path

from lxml import html
from pptx import Presentation

from finalize_presentation import slide_hashes

ROOT = Path(__file__).resolve().parents[1]
DECK_DIR = ROOT / "docs/presentation"
PPTX = DECK_DIR / "海温智测-最新版系统开发.pptx"
AUDITED = PPTX.with_suffix(".audited.html")


def main() -> None:
    source = html.fromstring(AUDITED.read_text(encoding="utf-8"))
    source_slides = source.xpath('//section[contains(concat(" ",normalize-space(@class)," ")," slide ")]')
    deck = Presentation(PPTX)
    assert len(source_slides) == len(deck.slides) == 10
    before = slide_hashes(PPTX)
    for number, (slide, node) in enumerate(zip(deck.slides, source_slides, strict=True), 1):
        notes = node.xpath('.//aside[@class="speaker-notes"]')[0].text_content()
        slide.notes_slide.notes_text_frame.text = f"第{number:02d}页｜海温智测·最新版系统开发\n\n{notes}\n\n编制日期：2026-11-08。界面与前端验收为11月8日；科学、模型、数据库实验按各页标注引用10月26日记录。"
    deck.save(PPTX)
    assert slide_hashes(PPTX) == before, "Notes must not change visible slide XML"
    deck = Presentation(PPTX)
    pages = []
    for number, (slide, node) in enumerate(zip(deck.slides, source_slides, strict=True), 1):
        shapes = [s for s in slide.shapes if s.has_text_frame and s.text.strip()]
        text = "\n".join(s.text for s in shapes)
        compact = re.sub(r"\s+", "", text)
        assert shapes and "\ufffd" not in text
        missing = [p.text_content() for p in node.xpath('.//*[@data-edit-id]')
                   if re.sub(r"\s+", "", p.text_content()) not in compact]
        assert not missing, f"Missing editable text on page {number}: {missing}"
        pages.append({"page": number, "editable_text_shapes": len(shapes), "shape_count": len(slide.shapes),
                      "all_source_text_preserved": True, "notes_present": bool(slide.notes_slide.notes_text_frame.text),
                      "slide_xml_unchanged_after_notes": True})
    with zipfile.ZipFile(PPTX) as archive:
        font_parts = len([n for n in archive.namelist() if n.startswith("ppt/fonts/")])
    qa_path = ROOT / '.local/presentation-latest/html-verified/verification.json'
    qa = json.loads(qa_path.read_text(encoding='utf-8'))
    assert not qa['page_errors'] and not qa['external_requests']
    assert all(not p['issues'] and not p['viewportOverflow'] for group in ('pages', 'phone') for p in qa[group])
    report = {
        "prepared_date": "2026-11-08", "application_revision": "7ff809d",
        "evidence_dates": {"ui_and_frontend": "2026-11-08", "science_database_and_model": "2026-10-26"},
        "slide_count": 10, "aspect_ratio": round(deck.slide_width/deck.slide_height, 9),
        "embedded_font_parts": font_parts, "slides": pages,
        "html_verification": {"desktop_pages": len(qa['pages']), "phone_pages": len(qa['phone']),
                              "geometry_issues": 0, "external_requests": qa['external_requests'],
                              "page_errors": qa['page_errors'], "arrow_navigation": qa['arrow_navigation'],
                              "space_navigation": qa['space_navigation'], "editing_enabled": qa['editing_enabled'],
                              "exported_html_bytes": qa['html_download_bytes']},
        "quantitative_geometry": {"page": 6, "meaning": "chronological train/validation/test proportions",
                                  "source_percentages": [60, 20, 20], "native_mark_widths_px": [492, 164, 164],
                                  "scale_px_per_percentage_point": 8.2, "gaps_excluded_from_scale": True},
        "artifacts": {},
        "scope": "Document package and offline HTML checks. PowerPoint page comparison recorded separately; no new external model or scientific tests claimed.",
    }
    for path in (PPTX, PPTX.with_suffix('.html'), AUDITED):
        content = path.read_text(encoding='utf-8').replace('\r\n', '\n').encode('utf-8') if path.suffix == '.html' else path.read_bytes()
        report['artifacts'][path.name] = {"bytes": path.stat().st_size, "sha256": hashlib.sha256(content).hexdigest(),
                                        "hash_normalization": "UTF-8 with LF line endings" if path.suffix == '.html' else "byte-exact"}
    (DECK_DIR / '最新版交付核验.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({"slides": 10, "editable_text_shapes": sum(p['editable_text_shapes'] for p in pages),
                      "font_parts": font_parts, "notes": 10, "visible_slide_xml": "unchanged"}))


if __name__ == '__main__':
    main()
