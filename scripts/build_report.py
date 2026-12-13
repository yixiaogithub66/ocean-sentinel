"""Build the editable Markdown course report as an embedded-font Chinese PDF.

The architecture, data flow and entity diagrams are native PDF vectors.
Run with the bundled Python runtime, or install reportlab, pillow and pypdf.
"""

from __future__ import annotations

import argparse
import html
import json
import re
from datetime import date
from math import atan2, cos, pi, sin
from pathlib import Path
from typing import Any

from PIL import Image as PillowImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    Image,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parents[1]
NAVY = colors.HexColor("#163544")
TEAL = colors.HexColor("#147D86")
GRAY = colors.HexColor("#53636C")
PALE = colors.HexColor("#EFF5F7")
LINE = colors.HexColor("#CAD7DC")
WIDTH = A4[0] - 46 * mm


def register_fonts(font_directory: Path) -> None:
    pdfmetrics.registerFont(
        TTFont("ReportSong", str(font_directory / "simsun.ttc"), subfontIndex=0)
    )
    pdfmetrics.registerFont(TTFont("ReportHei", str(font_directory / "simhei.ttf")))
    pdfmetrics.registerFont(TTFont("ReportCode", str(font_directory / "consola.ttf")))
    pdfmetrics.registerFontFamily(
        "ReportSong",
        normal="ReportSong",
        bold="ReportHei",
        italic="ReportSong",
        boldItalic="ReportHei",
    )


def make_styles() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle(
        "ChineseBody",
        fontName="ReportSong",
        fontSize=11.2,
        leading=19.2,
        textColor=colors.HexColor("#202B31"),
        alignment=TA_JUSTIFY,
        wordWrap="CJK",
        firstLineIndent=22.4,
        spaceAfter=8,
        allowWidows=0,
        allowOrphans=0,
    )
    result = {"body": base}
    result["h2"] = ParagraphStyle(
        "Section",
        parent=base,
        fontName="ReportHei",
        fontSize=16,
        leading=23,
        firstLineIndent=0,
        spaceBefore=15,
        spaceAfter=9,
        keepWithNext=True,
        alignment=TA_LEFT,
        textColor=NAVY,
    )
    result["h3"] = ParagraphStyle(
        "Subsection",
        parent=result["h2"],
        fontSize=12.5,
        leading=20,
        spaceBefore=11,
        spaceAfter=7,
    )
    result["caption"] = ParagraphStyle(
        "Caption",
        parent=base,
        fontSize=9.2,
        leading=14,
        firstLineIndent=0,
        alignment=TA_CENTER,
        spaceBefore=5,
        spaceAfter=11,
        textColor=GRAY,
    )
    result["table"] = ParagraphStyle(
        "TableCell",
        parent=base,
        fontSize=8.6,
        leading=13.2,
        firstLineIndent=0,
        alignment=TA_LEFT,
        spaceAfter=0,
        allowWidows=1,
        allowOrphans=1,
    )
    result["table_head"] = ParagraphStyle(
        "TableHead",
        parent=result["table"],
        fontName="ReportHei",
        textColor=colors.white,
    )
    result["reference"] = ParagraphStyle(
        "Reference",
        parent=base,
        firstLineIndent=0,
        fontSize=9.5,
        leading=16.3,
        spaceAfter=8,
        alignment=TA_LEFT,
    )
    result["code"] = ParagraphStyle(
        "CodeBlock",
        parent=result["table"],
        fontName="ReportCode",
        fontSize=8.4,
        leading=12.2,
        backColor=PALE,
        borderPadding=8,
        spaceAfter=10,
    )
    result["toc_title"] = ParagraphStyle(
        "ContentsTitle", parent=result["h2"], fontSize=22, leading=30, spaceAfter=24
    )
    return result


def inline(text: str, *, citations: bool = True) -> str:
    """Escape source text before introducing the supported Markdown markup."""
    value = (
        html.escape(text)
        .replace("\u2011", "-")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
    )
    # Explicit Markdown links are converted before ordinary bare URLs.
    links: list[str] = []

    def link(match: re.Match[str]) -> str:
        label, target = match.groups()
        if target.startswith(("https://", "http://", "#")):
            rendered = f'<a href="{target}" color="#147D86">{label}</a>'
        else:
            rendered = label
        links.append(rendered)
        return f"@@LINK{len(links) - 1}@@"

    value = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, value)
    value = re.sub(r"`([^`]+)`", r'<font face="ReportCode" size="9">\1</font>', value)
    value = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", value)
    value = re.sub(
        r"https?://[^\s<>（）；。，]+",
        lambda m: f'<a href="{m.group()}" color="#147D86">{m.group()}</a>',
        value,
    )
    if citations:
        value = re.sub(
            r"\[(\d+)\]", r'<a href="#ref\1" color="#147D86">[\1]</a>', value
        )
    for index, rendered in enumerate(links):
        value = value.replace(f"@@LINK{index}@@", rendered)
    return value


def draw_arrow(canvas: Any, *points: tuple[float, float]) -> None:
    canvas.setStrokeColor(GRAY)
    canvas.setLineWidth(0.9)
    path = canvas.beginPath()
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    canvas.drawPath(path)
    x, y = points[-1]
    px, py = points[-2]
    angle = atan2(y - py, x - px)
    canvas.setFillColor(GRAY)
    tip = canvas.beginPath()
    tip.moveTo(x, y)
    for side in (angle - pi / 7, angle + pi / 7):
        tip.lineTo(x - 5 * cos(side), y - 5 * sin(side))
    tip.close()
    canvas.drawPath(tip, stroke=0, fill=1)


class ArchitectureDiagram(Flowable):
    """Vector architecture with distinct science import and safe SQL paths."""

    def __init__(self, width: float = WIDTH) -> None:
        super().__init__()
        self.width, self.height = width, 180

    def draw(self) -> None:
        canvas = self.canv
        scale = self.width / 470
        canvas.saveState()
        canvas.scale(scale, scale)

        def box(
            x: float, y: float, title: str, detail: str, accent: bool = False
        ) -> None:
            canvas.setFillColor(TEAL if accent else PALE)
            canvas.setStrokeColor(TEAL if accent else LINE)
            canvas.roundRect(x, y, 136, 38, 4, stroke=1, fill=1)
            canvas.setFillColor(colors.white if accent else NAVY)
            canvas.setFont("ReportHei", 11)
            canvas.drawCentredString(x + 68, y + 22, title)
            canvas.setFont("ReportSong", 8.6)
            canvas.drawCentredString(x + 68, y + 8, detail)

        box(2, 136, "中文浏览器客户端", "React / TypeScript")
        box(164, 136, "FastAPI 业务接口", "同步评估阈值与检测海洋热浪")
        box(326, 136, "PostgreSQL", "观测、任务、结果与审计", True)
        box(2, 70, "NOAA 公开资料", "OISST v2.1 日网格")
        box(164, 70, "独立 worker", "领取任务并续租")
        box(326, 70, "后台任务", "导入、增量同步、预测与回测")
        box(2, 4, "DeepSeek", "生成候选 SQL")
        box(164, 4, "SQL 安全守卫", "AST / 显式视图白名单")
        box(326, 4, "独立只读连接", "只读事务 / 超时 / 限行")
        for y in (155, 89, 23):
            draw_arrow(canvas, (138, y), (164, y))
            draw_arrow(canvas, (300, y), (326, y))
        draw_arrow(canvas, (342, 136), (342, 122), (232, 122), (232, 108))
        draw_arrow(canvas, (394, 108), (394, 136))
        draw_arrow(canvas, (462, 23), (469, 23), (469, 155), (462, 155))
        canvas.restoreState()


class DataFlowDiagram(Flowable):
    """Use the report's Mermaid labels, with fixed routing for the two analysis branches."""

    def __init__(self, block: list[str]) -> None:
        super().__init__()
        self.width, self.height = WIDTH, 410
        source = "\n".join(block)
        self.labels = dict(re.findall(r"^\s*([EPD]\d+)[\[(]+([^\])]+)", source, re.MULTILINE))
        self.flows = {
            (start, end): label
            for start, label, end in re.findall(r"(\w+) -->\|([^|]+)\| (\w+)", source)
        }

    def draw(self) -> None:
        c = self.canv
        c.saveState()
        c.scale(self.width / 470, self.width / 470)
        nodes = self.labels.copy()
        flows = self.flows.copy()

        def node(key: str, x: int, y: int) -> None:
            text = nodes.pop(key)
            c.setLineWidth(1)
            c.setStrokeColor(TEAL if key[0] != "E" else GRAY)
            c.setFillColor(PALE)
            if key.startswith("D"):
                for edge in (y - 13, y + 13):
                    c.line(x - 55, edge, x + 55, edge)
            elif key.startswith("P"):
                c.roundRect(x - 58, y - 15, 116, 30, 12, fill=1)
            else:
                c.rect(x - 33, y - 13, 66, 26)
            c.setFillColor(NAVY)
            c.setFont("ReportHei", 10.5)
            c.drawCentredString(x, y - 3.6, text)

        def flow(start: str, end: str, x: int, y: int, *path: tuple[int, int]) -> None:
            draw_arrow(c, *path)
            c.setFillColor(GRAY)
            c.setFont("ReportSong", 9)
            c.drawCentredString(x, y, flows.pop((start, end)))

        for x, column in (
            (90, ("E1", "P1", "D1", "P3", "D3")),
            (380, ("E2", "P2", "D2", "P4", "D4")),
        ):
            for key, y in zip(column, (391, 322, 256, 163, 95), strict=True):
                node(key, x, y)
        node("E3", 235, 163)
        node("E4", 235, 95)
        node("P5", 235, 26)
        flow("E1", "P1", 45, 355, (77, 378), (77, 337))
        flow("E2", "P1", 235, 363, (364, 378), (364, 357), (110, 357), (110, 337))
        flow("E2", "P2", 425, 355, (393, 378), (393, 337))
        flow("P1", "D1", 132, 285, (90, 307), (90, 269))
        flow("P2", "D2", 421, 285, (380, 307), (380, 269))
        flow("D1", "P3", 43, 207, (74, 243), (74, 178))
        flow("D1", "P4", 235, 216, (110, 243), (110, 210), (360, 210), (360, 178))
        flow("D2", "P4", 428, 207, (396, 243), (396, 178))
        flow("E3", "P3", 175, 169, (202, 163), (148, 163))
        flow("E3", "P4", 295, 169, (268, 163), (322, 163))
        flow("P3", "D3", 53, 125, (90, 148), (90, 108))
        flow("P4", "D4", 417, 125, (380, 148), (380, 108))
        flow("D3", "P5", 133, 32, (90, 82), (90, 26), (177, 26))
        flow("D4", "P5", 337, 32, (380, 82), (380, 26), (293, 26))
        flow("E4", "P5", 198, 59, (221, 82), (221, 41))
        flow("P5", "E4", 278, 59, (249, 41), (249, 82))
        if nodes or flows:
            raise ValueError(f"Missing layout for data flow nodes {nodes} or edges {flows}")
        c.restoreState()


class ERDiagram(Flowable):
    """Core FK relations, with table groups stated explicitly rather than hidden."""

    def __init__(self, width: float = WIDTH) -> None:
        super().__init__()
        self.width, self.height = width, 242

    def draw(self) -> None:
        c = self.canv
        c.saveState()
        c.scale(self.width / 470, self.width / 470)

        def box(x: float, y: float, name: str, key: str) -> None:
            c.setFillColor(PALE)
            c.setStrokeColor(LINE)
            c.roundRect(x, y, 106, 48, 4, fill=1, stroke=1)
            c.setFont("ReportHei", 10.3)
            c.setFillColor(NAVY)
            c.drawCentredString(x + 53, y + 29, name)
            c.setFont("ReportCode", 7.7)
            c.setFillColor(GRAY)
            c.drawCentredString(x + 53, y + 12, key)

        def relation(
            x1: float,
            y1: float,
            x2: float,
            y2: float,
            label: str,
            dx: float = 0,
            dy: float = 0,
        ) -> None:
            c.setStrokeColor(TEAL)
            c.setLineWidth(1)
            c.line(x1, y1, x2, y2)
            c.setFont("ReportCode", 8)
            c.setFillColor(TEAL)
            c.drawCentredString((x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy, label)

        for x, name, key in [
            (2, "海域", "sea_areas"),
            (122, "监测网格", "monitoring_points"),
            (242, "每日观测", "observations"),
            (362, "资料来源", "data_sources"),
        ]:
            box(x, 176, name, key)
        for x, name, key in [
            (2, "阈值规则", "alert_rules"),
            (122, "预警快照", "alerts"),
            (242, "预测运行", "forecast_runs"),
            (362, "逐日预测", "forecasts"),
        ]:
            box(x, 80, name, key)
        relation(108, 200, 122, 200, "1:N", dy=7)
        relation(228, 200, 242, 200, "1:N", dy=7)
        relation(348, 200, 362, 200, "N:1", dy=7)
        relation(108, 104, 122, 104, "1:N", dy=7)
        relation(348, 104, 362, 104, "1:N", dy=7)
        relation(175, 176, 175, 128, "1:N", dx=14)
        relation(295, 176, 228, 128, "1:N", dx=13, dy=-4)
        relation(228, 183, 266, 128, "1:N", dx=-20, dy=-5)
        c.setFont("ReportSong", 8.7)
        c.setFillColor(GRAY)
        c.drawString(
            3, 55, "导入运行关联来源与每日观测；用户关联规则创建、预警确认与行为日志。"
        )
        c.drawString(
            3,
            36,
            "任务与分片、回测运行与逐格指标均为一对多。每个资料来源至多对应一条增量水位记录。",
        )
        c.drawString(
            3,
            17,
            "一套气候态基线可关联多条逐日统计与热浪事件，两类记录均通过外键关联监测网格。",
        )
        c.restoreState()


class ReportDocument(BaseDocTemplate):
    def __init__(self, filename: str, styles: dict[str, ParagraphStyle]) -> None:
        super().__init__(
            filename,
            pagesize=A4,
            leftMargin=24 * mm,
            rightMargin=22 * mm,
            topMargin=23 * mm,
            bottomMargin=20 * mm,
            title="海温智测数据库课程设计报告",
            author="易潇",
        )
        self.styles = styles
        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id="body",
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        self.addPageTemplates(
            PageTemplate(id="report", frames=[frame], onPage=self.page_chrome)
        )

    def page_chrome(self, canvas: Any, doc: Any) -> None:
        if doc.page == 1:
            return
        canvas.saveState()
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.5)
        canvas.line(
            self.leftMargin, A4[1] - 15 * mm, A4[0] - self.rightMargin, A4[1] - 15 * mm
        )
        canvas.setFillColor(GRAY)
        canvas.setFont("ReportSong", 8)
        canvas.drawString(
            self.leftMargin, A4[1] - 12 * mm, "海温智测  /  数据库课程设计报告"
        )
        canvas.drawRightString(
            A4[0] - self.rightMargin, A4[1] - 12 * mm, "Ocean Sentinel"
        )
        canvas.setFont("ReportSong", 8.5)
        canvas.drawCentredString(A4[0] / 2, 11 * mm, f"第 {doc.page - 1} 页")
        canvas.restoreState()

    def afterFlowable(self, flowable: Any) -> None:
        if isinstance(flowable, Paragraph) and hasattr(flowable, "report_bookmark"):
            key = flowable.report_bookmark
            title = flowable.getPlainText()
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(title, key, level=0, closed=False)
            self.notify("TOCEntry", (0, title, self.page - 1, key))


def markdown_table(lines: list[str], styles: dict[str, ParagraphStyle]) -> Table:
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")] for line in lines
    ]
    if len(rows) > 1 and all(
        re.fullmatch(r":?-{2,}:?", cell.replace(" ", "")) for cell in rows[1]
    ):
        rows.pop(1)
    count = max(len(row) for row in rows)
    rows = [row + [""] * (count - len(row)) for row in rows]
    if count == 4:
        weights = [0.13, 0.29, 0.29, 0.29]
    elif count == 3:
        weights = [0.22, 0.39, 0.39]
    elif count == 2:
        weights = [0.26, 0.74]
    else:
        weights = [1 / count] * count
    content = [
        [
            Paragraph(
                inline(cell, citations=False),
                styles["table_head"] if index == 0 else styles["table"],
            )
            for cell in row
        ]
        for index, row in enumerate(rows)
    ]
    table = Table(
        content, colWidths=[WIDTH * w for w in weights], repeatRows=1, hAlign="LEFT"
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.4, LINE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
            ]
        )
    )
    return table


def cover(
    title: str, metadata: list[str], styles: dict[str, ParagraphStyle]
) -> list[Flowable]:
    cover_title = ParagraphStyle(
        "CoverTitle",
        fontName="ReportHei",
        fontSize=36,
        leading=48,
        alignment=TA_CENTER,
        textColor=NAVY,
        wordWrap="CJK",
    )
    subtitle = ParagraphStyle(
        "CoverSubtitle", parent=cover_title, fontSize=21, leading=33
    )
    meta = ParagraphStyle(
        "CoverMeta",
        parent=styles["body"],
        alignment=TA_CENTER,
        firstLineIndent=0,
        textColor=GRAY,
        fontSize=11,
        leading=20,
        spaceAfter=14,
    )
    if "：" in title:
        name, detail = title.split("：", 1)
    else:
        name, detail = title, ""
    return [
        Spacer(1, 57 * mm),
        Paragraph("Ocean Sentinel", meta),
        Paragraph(inline(name), cover_title),
        Spacer(1, 10 * mm),
        Paragraph(inline(detail), subtitle),
        Spacer(1, 12 * mm),
        Table(
            [[""]],
            colWidths=[65 * mm],
            rowHeights=[2],
            style=[("BACKGROUND", (0, 0), (-1, -1), TEAL)],
        ),
        Spacer(1, 18 * mm),
        *[Paragraph(inline(line), meta) for line in metadata],
        Spacer(1, 20 * mm),
        Paragraph(date.today().strftime("%Y 年 %m 月 %d 日"), meta),
        PageBreak(),
    ]


def screenshot_flowables(
    directory: Path, styles: dict[str, ParagraphStyle]
) -> list[Flowable]:
    if not directory.exists():
        return []
    files = sorted([*directory.glob("*.png"), *directory.glob("*.jpg")])[:3]
    if not files:
        return []
    items: list[Flowable] = []
    labels = {
        "dashboard": "历史资料概览与海温网格展示",
        "ai": "自然语言 SQL 与实际执行结果",
        "forecast": "统计预测与真实回测指标",
        "alerts": "基于资料日期的阈值预警",
    }
    for index, path in enumerate(files, 1):
        with PillowImage.open(path) as source:
            w, h = source.size
        image_width = min(WIDTH, w)
        image_height = image_width * h / w
        max_height = 360 if index == 1 else 420
        if image_height > max_height:
            image_width *= max_height / image_height
            image_height = max_height
        figure = Image(str(path), width=image_width, height=image_height)
        label = next(
            (text for key, text in labels.items() if key in path.stem.lower()),
            "浏览器实际业务页面",
        )
        items.append(
            KeepTogether(
                [
                    *(
                        [Paragraph("系统实际运行界面", styles["h3"])]
                        if index == 1
                        else []
                    ),
                    figure,
                    Paragraph(
                        f"图 3-{index}  {label}（本地运行截图）", styles["caption"]
                    ),
                ]
            )
        )
        items.append(PageBreak())
    return items


def build(
    source: Path, output: Path, *, media: Path, allow_placeholders: bool
) -> dict[str, Any]:
    content = source.read_text(encoding="utf-8")
    if not allow_placeholders and ("运行证据待整合" in content or "TODO" in content):
        raise ValueError("正文仍有运行证据占位符，拒绝生成最终报告")
    styles = make_styles()
    lines = content.splitlines()
    title = lines[0].lstrip("# ")
    first_heading = next(
        index for index, line in enumerate(lines) if line.startswith("## ")
    )
    metadata = [line for line in lines[1:first_heading] if line.strip()]
    story = cover(title, metadata, styles)
    story.extend([Paragraph("目录", styles["toc_title"])])
    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle(
            "TocEntry",
            fontName="ReportSong",
            fontSize=11.3,
            leading=22,
            leftIndent=0,
            firstLineIndent=0,
            spaceBefore=4,
            textColor=NAVY,
            wordWrap="CJK",
        )
    ]
    toc.dotsMinLevel = 0
    story.extend([toc, PageBreak()])
    paragraph: list[str] = []
    inserted_er, inserted_screens = False, False
    in_references, heading_number = False, 0

    def flush() -> None:
        if paragraph:
            text = " ".join(paragraph)
            style = styles["reference"] if in_references else styles["body"]
            anchor = ""
            match = re.match(r"^(\d+)\.\s", text) if in_references else None
            if match:
                anchor = f'<a name="ref{match.group(1)}"/>'
            story.append(
                Paragraph(anchor + inline(text, citations=not in_references), style)
            )
            paragraph.clear()

    index = first_heading
    while index < len(lines):
        line = lines[index]
        if line.startswith(("## ", "### ")):
            flush()
            name = line.lstrip("# ")
            if name.startswith("十三、") and not inserted_screens:
                story.extend(screenshot_flowables(media, styles))
                inserted_screens = True
            in_references = name == "参考资料"
            style = styles["h3"] if line.startswith("###") else styles["h2"]
            heading = Paragraph(inline(name, citations=False), style)
            if line.startswith("## "):
                heading_number += 1
                heading.report_bookmark = f"section_{heading_number}"
            story.append(heading)
            if name.startswith("五、") and not inserted_er:
                story.pop()  # Keep the section heading on the same page as its figure.
                story.append(
                    KeepTogether(
                        [
                            heading,
                            ERDiagram(),
                            Paragraph(
                                "图 2  主要实体关联与运行记录分离", styles["caption"]
                            ),
                        ]
                    )
                )
                inserted_er = True
            index += 1
            continue
        if line.startswith("```"):
            flush()
            language = line[3:].strip()
            block: list[str] = []
            index += 1
            while index < len(lines) and not lines[index].startswith("```"):
                block.append(lines[index])
                index += 1
            if language == "mermaid":
                data_flow = "%% DFD" in (row.strip() for row in block)
                diagram = DataFlowDiagram(block) if data_flow else ArchitectureDiagram()
                caption = (
                    "图 1-2  海温预测与海洋热浪检测数据流图（DFD）"
                    if data_flow else "图 1-1  应用架构与资料、分析及安全查询路径"
                )
                story.append(
                    KeepTogether([diagram, Paragraph(caption, styles["caption"])])
                )
            else:
                story.append(
                    Paragraph(
                        "<br/>".join(
                            html.escape(row).replace(" ", "&#160;") for row in block
                        ),
                        styles["code"],
                    )
                )
            index += 1
            continue
        if line.strip().startswith("|"):
            flush()
            table_lines = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                table_lines.append(lines[index])
                index += 1
            story.extend([markdown_table(table_lines, styles), Spacer(1, 8)])
            continue
        match = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", line.strip())
        if match:
            flush()
            target = (source.parent / match.group(2)).resolve()
            if target.exists():
                with PillowImage.open(target) as image:
                    w, h = image.size
                story.append(
                    KeepTogether(
                        [
                            Image(str(target), width=WIDTH, height=WIDTH * h / w),
                            Paragraph(inline(match.group(1)), styles["caption"]),
                        ]
                    )
                )
            index += 1
            continue
        if not line.strip():
            flush()
        else:
            # Numbered references stay separate even without empty source lines.
            if in_references and re.match(r"^\d+\.\s", line):
                flush()
            paragraph.append(line.strip())
        index += 1
    flush()
    output.parent.mkdir(parents=True, exist_ok=True)
    document = ReportDocument(str(output), styles)
    document.multiBuild(story, maxPasses=5)
    from pypdf import PdfReader

    reader = PdfReader(output)
    result = {
        "output": str(output),
        "pages": len(reader.pages),
        "bytes": output.stat().st_size,
        "outline_entries": len(reader.outline),
        "hyperlinks": sum(len(page.get("/Annots", [])) for page in reader.pages),
        "source_han_characters": len(re.findall(r"[\u4e00-\u9fff]", content)),
        "screenshots": len(list(media.glob("*.png"))) if media.exists() else 0,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build the Chinese course-report PDF from Markdown"
    )
    parser.add_argument(
        "--source", type=Path, default=ROOT / "docs" / "course-report.md"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "docs" / "海温智测课程设计报告.pdf"
    )
    parser.add_argument("--media", type=Path, default=ROOT / "docs" / "media")
    parser.add_argument("--font-dir", type=Path, default=Path("C:/Windows/Fonts"))
    parser.add_argument(
        "--allow-placeholders",
        action="store_true",
        help="Only for an explicitly named draft output",
    )
    args = parser.parse_args()
    if args.allow_placeholders and "draft" not in args.output.name.lower():
        parser.error("--allow-placeholders requires an explicitly named draft PDF")
    register_fonts(args.font_dir)
    build(
        args.source,
        args.output,
        media=args.media,
        allow_placeholders=args.allow_placeholders,
    )


if __name__ == "__main__":
    main()
