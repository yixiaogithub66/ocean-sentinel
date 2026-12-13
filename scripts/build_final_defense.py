"""Build the final 12-page course-design defence deck from verified evidence."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/presentation/海温智测-期末答辩.pptx"
MEDIA = ROOT / "docs/media/final"

SLIDE_W = 13.333
SLIDE_H = 7.5

NAVY = RGBColor(0x14, 0x24, 0x2D)
NAVY_SOFT = RGBColor(0x20, 0x36, 0x41)
TEAL = RGBColor(0x13, 0x7C, 0x7B)
TEAL_BRIGHT = RGBColor(0x2A, 0xA9, 0xA0)
GOLD = RGBColor(0xC2, 0x96, 0x58)
CREAM = RGBColor(0xF4, 0xF0, 0xE8)
PAPER = RGBColor(0xFB, 0xF9, 0xF4)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x20, 0x2B, 0x31)
MUTED = RGBColor(0x67, 0x76, 0x7D)
MUTED_DARK = RGBColor(0xAE, 0xC3, 0xC9)
LINE = RGBColor(0xD8, 0xD2, 0xC6)
LINE_DARK = RGBColor(0x35, 0x55, 0x62)
PALE_TEAL = RGBColor(0xE7, 0xF2, 0xEF)
PALE_GOLD = RGBColor(0xF4, 0xEB, 0xDC)

FONT_CN = "Microsoft YaHei"
FONT_NUM = "Segoe UI"
FONT_MONO = "Consolas"


def inches(value: float) -> Inches:
    return Inches(value)


def set_background(slide, color: RGBColor) -> None:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, 0, 0, inches(SLIDE_W), inches(SLIDE_H)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()


def add_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    *,
    size: float = 14,
    color: RGBColor = INK,
    bold: bool = False,
    font: str = FONT_CN,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    margin: float = 0,
    line_spacing: float = 1.0,
    italic: bool = False,
):
    box = slide.shapes.add_textbox(inches(x), inches(y), inches(w), inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = inches(margin)
    tf.margin_right = inches(margin)
    tf.margin_top = inches(margin)
    tf.margin_bottom = inches(margin)
    tf.vertical_anchor = valign
    lines = text.split("\n")
    for index, line in enumerate(lines):
        paragraph = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = line_spacing
        paragraph.space_before = Pt(0)
        paragraph.space_after = Pt(0)
        run = paragraph.add_run()
        run.text = line
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color
    return box


def add_rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: RGBColor,
    *,
    line: RGBColor | None = None,
    radius: float | None = None,
    line_width: float = 0.8,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius is not None else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(
        shape_type, inches(x), inches(y), inches(w), inches(h)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(line_width)
    if radius is not None and shape.adjustments:
        shape.adjustments[0] = radius
    return shape


def add_line(
    slide,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: RGBColor,
    width: float = 1.0,
) -> None:
    connector = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT,
        inches(x1),
        inches(y1),
        inches(x2),
        inches(y2),
    )
    connector.line.color.rgb = color
    connector.line.width = Pt(width)


def add_picture_cover(slide, path: Path, x: float, y: float, w: float, h: float) -> None:
    with Image.open(path) as image:
        image_w, image_h = image.size
    image_aspect = image_w / image_h
    target_aspect = w / h
    picture = slide.shapes.add_picture(
        str(path), inches(x), inches(y), inches(w), inches(h)
    )
    if image_aspect > target_aspect:
        visible = target_aspect / image_aspect
        crop = (1 - visible) / 2
        picture.crop_left = crop
        picture.crop_right = crop
    elif image_aspect < target_aspect:
        visible = image_aspect / target_aspect
        crop = (1 - visible) / 2
        picture.crop_top = crop
        picture.crop_bottom = crop


def add_picture_fit(slide, path: Path, x: float, y: float, w: float, h: float) -> None:
    with Image.open(path) as image:
        image_w, image_h = image.size
    scale = min(w / image_w, h / image_h)
    picture_w = image_w * scale
    picture_h = image_h * scale
    slide.shapes.add_picture(
        str(path),
        inches(x + (w - picture_w) / 2),
        inches(y + (h - picture_h) / 2),
        inches(picture_w),
        inches(picture_h),
    )


def add_header(slide, section: str, page: int, dark: bool = False) -> None:
    color = MUTED_DARK if dark else MUTED
    add_text(
        slide,
        0.58,
        0.34,
        6.8,
        0.28,
        "海温智测  /  OCEAN SENTINEL",
        size=9.5,
        color=color,
        bold=True,
    )
    add_text(
        slide,
        8.8,
        0.34,
        3.95,
        0.28,
        section,
        size=9.5,
        color=color,
        align=PP_ALIGN.RIGHT,
    )
    add_line(
        slide,
        0.58,
        0.76,
        12.75,
        0.76,
        LINE_DARK if dark else LINE,
        0.8,
    )
    add_text(
        slide,
        12.35,
        7.08,
        0.42,
        0.2,
        f"{page:02d}",
        size=9,
        color=color,
        font=FONT_NUM,
        align=PP_ALIGN.RIGHT,
    )


def add_title(
    slide,
    title: str,
    lead: str,
    *,
    dark: bool = False,
    y: float = 0.94,
    title_size: float = 28,
) -> None:
    title_color = WHITE if dark else NAVY
    lead_color = MUTED_DARK if dark else MUTED
    add_text(
        slide,
        0.58,
        y,
        12.15,
        0.55,
        title,
        size=title_size,
        color=title_color,
        bold=True,
        font=FONT_CN,
    )
    add_text(
        slide,
        0.6,
        y + 0.62,
        11.9,
        0.4,
        lead,
        size=12.5,
        color=lead_color,
    )


def add_source(
    slide, text: str, *, dark: bool = False, y: float = 7.05
) -> None:
    add_text(
        slide,
        0.58,
        y,
        11.5,
        0.2,
        text,
        size=8.2,
        color=MUTED_DARK if dark else MUTED,
    )


def add_metric(
    slide,
    x: float,
    y: float,
    w: float,
    value: str,
    label: str,
    *,
    dark: bool = False,
    accent: RGBColor | None = None,
    value_size: float = 30,
    label_size: float = 10.5,
) -> None:
    accent = accent or (TEAL_BRIGHT if dark else TEAL)
    add_text(
        slide,
        x,
        y,
        w,
        0.56,
        value,
        size=value_size,
        color=accent if dark else NAVY,
        bold=True,
        font=FONT_NUM,
        valign=MSO_ANCHOR.BOTTOM,
    )
    add_text(
        slide,
        x,
        y + 0.55,
        w,
        0.45,
        label,
        size=label_size,
        color=MUTED_DARK if dark else MUTED,
        line_spacing=1.1,
    )


def add_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def build() -> None:
    prs = Presentation()
    prs.slide_width = inches(SLIDE_W)
    prs.slide_height = inches(SLIDE_H)
    blank = prs.slide_layouts[6]
    prs.core_properties.author = "易潇"
    prs.core_properties.title = "海温智测：数据库系统原理课程设计期末答辩"
    prs.core_properties.subject = "PostgreSQL海表温度监测、异常分析与自然语言查询系统"

    # ------------------------------------------------------------------ 01 cover
    slide = prs.slides.add_slide(blank)
    set_background(slide, NAVY)
    for x, y, d, width in [
        (9.2, -1.5, 5.9, 1.0),
        (10.5, 4.3, 4.8, 0.7),
        (8.4, 5.3, 6.4, 0.55),
    ]:
        circle = slide.shapes.add_shape(
            MSO_SHAPE.OVAL, inches(x), inches(y), inches(d), inches(d)
        )
        circle.fill.background()
        circle.line.color.rgb = RGBColor(0x2E, 0x6F, 0x73)
        circle.line.width = Pt(width)
    add_text(
        slide,
        0.72,
        0.55,
        5.5,
        0.35,
        "海温智测  /  OCEAN SENTINEL",
        size=10,
        color=RGBColor(0x9F, 0xC1, 0xC7),
        bold=True,
    )
    add_text(
        slide,
        0.72,
        1.32,
        9.6,
        0.35,
        "数据库系统原理课程设计  ·  2026 年秋",
        size=11,
        color=GOLD,
        bold=True,
    )
    add_text(
        slide,
        0.68,
        1.78,
        6.4,
        1.0,
        "海温智测",
        size=54,
        color=WHITE,
        bold=True,
    )
    add_text(
        slide,
        0.75,
        2.72,
        7.5,
        1.1,
        "基于 PostgreSQL 的海表温度监测、\n异常分析与自然语言查询系统",
        size=19,
        color=RGBColor(0xDF, 0xEA, 0xE9),
        line_spacing=1.35,
    )
    add_line(slide, 0.75, 4.12, 6.0, 4.12, TEAL_BRIGHT, 2.0)
    for x, value, label in [
        (0.75, "190,819", "条真实观测"),
        (3.55, "173", "个活动分析格点"),
        (6.15, "1,103", "个资料日"),
    ]:
        add_metric(
            slide,
            x,
            4.48,
            2.25,
            value,
            label,
            dark=True,
            accent=GOLD,
            value_size=31,
        )
    add_text(
        slide,
        0.75,
        6.35,
        7.0,
        0.45,
        "资料截止 2026-01-07  ·  NOAA OISST v2.1 网格分析  ·  非实时测站",
        size=10.5,
        color=RGBColor(0x9F, 0xC1, 0xC7),
    )
    add_text(
        slide,
        9.2,
        6.84,
        3.35,
        0.5,
        "易潇  ·  2453783\n2026-12-13",
        size=10,
        color=RGBColor(0xD7, 0xE3, 0xE4),
        align=PP_ALIGN.RIGHT,
        line_spacing=1.25,
    )
    add_notes(
        slide,
        "开场说明：本项目不是一张静态海温图，而是把公开网格分析资料组织成可检索、可分析、可追溯的 PostgreSQL 应用。"
        "当前演示库包含 190,819 条观测、173 个活动分析格点和 1,103 个资料日，资料截止 2026-01-07。"
        "必须明确它是历史网格分析，不是实时现场测站。"
    )

    # ------------------------------------------------------- 02 problem and goals
    slide = prs.slides.add_slide(blank)
    set_background(slide, CREAM)
    add_header(slide, "01 / 问题定义与目标", 2)
    add_title(
        slide,
        "把不可复查的表格，变成可解释的数据链",
        "问题定义来自真实使用场景：找到资料、解释变化、保存分析依据。",
    )
    cards = [
        (
            "01",
            "资料碎片化",
            "CSV 文件重复、列名漂移、来源说明丢失；修改阈值或重跑预测时难以回到原始批次。",
            GOLD,
        ),
        (
            "02",
            "分析不可追溯",
            "只保存一张图表，无法回答：哪一天、哪个格点、哪次运行、哪个模型。",
            TEAL,
        ),
        (
            "03",
            "安全边界不清",
            "自然语言模型如果直接接触数据库，写入、越权表与无界查询会突破课程应用边界。",
            RGBColor(0x7C, 0x60, 0x8B),
        ),
    ]
    for index, (num, title, detail, accent) in enumerate(cards):
        x = 0.58 + index * 4.12
        add_rect(slide, x, 2.28, 3.82, 3.05, WHITE, line=LINE, radius=0.05)
        add_rect(slide, x, 2.28, 3.82, 0.08, accent)
        add_text(slide, x + 0.28, 2.55, 0.55, 0.3, num, size=12, color=accent, bold=True, font=FONT_NUM)
        add_text(slide, x + 0.28, 2.92, 2.95, 0.4, title, size=17, color=NAVY, bold=True)
        add_text(slide, x + 0.28, 3.52, 3.25, 1.35, detail, size=11.5, color=MUTED, line_spacing=1.55)
    goal = (
        "设计目标：真实资料可追溯  ·  约束在数据库内生效  ·  分析结果有运行记录  ·  长任务可恢复  ·  界面区分历史与实时"
    )
    add_rect(slide, 0.58, 5.62, 12.2, 0.82, NAVY, radius=0.05)
    add_text(slide, 0.86, 5.82, 11.65, 0.35, goal, size=12, color=WHITE, bold=True)
    lifecycle = ["问题定义", "可行性", "需求分析", "总体/详细设计", "实现与测试", "运行维护"]
    for i, label in enumerate(lifecycle):
        x = 0.7 + i * 2.08
        add_text(slide, x, 6.68, 1.75, 0.22, label, size=8.8, color=MUTED, align=PP_ALIGN.CENTER)
        if i < len(lifecycle) - 1:
            add_text(slide, x + 1.7, 6.64, 0.42, 0.22, "›", size=12, color=TEAL, align=PP_ALIGN.CENTER)
    add_source(slide, "依据：docs/requirements.md；docs/course-report.md 第一至三章。")
    add_notes(
        slide,
        "先讲问题，再讲目标。三类问题分别对应资料、分析过程和安全边界；设计目标不是堆功能，而是让每条事实可追溯、每个约束在数据库内生效、每个长任务可恢复。"
    )

    # ---------------------------------------------------------- 03 roles and pages
    slide = prs.slides.add_slide(blank)
    set_background(slide, PAPER)
    add_header(slide, "02 / 需求分析与角色", 3)
    add_title(
        slide,
        "七页界面，围绕三类用户任务组织",
        "查看者看资料，分析者做判断，管理员维护资料与访问边界。",
    )
    add_rect(slide, 0.58, 2.1, 4.28, 4.62, WHITE, line=LINE, radius=0.03)
    add_picture_cover(slide, MEDIA / "dashboard.png", 0.66, 2.18, 4.12, 4.46)
    add_text(slide, 0.74, 6.66, 3.95, 0.2, "2026-12-07 真实浏览器截图", size=8.5, color=MUTED, align=PP_ALIGN.CENTER)
    roles = [
        ("查看者", "定位资料与变化", "海域总览、观测筛选、时序与受限 CSV；日期和来源始终可见。", TEAL),
        ("分析者", "保存判断依据", "确认预警、运行预测、自然语言或安全 SQL；结果关联运行或查询记录。", GOLD),
        ("管理员", "维护事实与边界", "用户、格点、规则、导入与审计；服务端统一校验权限。", RGBColor(0x7C, 0x60, 0x8B)),
    ]
    add_text(slide, 5.2, 2.12, 3.0, 0.35, "3 类角色  /  7 个业务页面", size=11, color=TEAL, bold=True)
    for i, (name, tagline, detail, accent) in enumerate(roles):
        y = 2.62 + i * 1.38
        add_rect(slide, 5.2, y, 7.52, 1.12, WHITE, line=LINE, radius=0.05)
        add_rect(slide, 5.2, y, 0.08, 1.12, accent)
        add_text(slide, 5.48, y + 0.16, 1.0, 0.25, name, size=12.5, color=NAVY, bold=True)
        add_text(slide, 6.5, y + 0.16, 2.4, 0.25, tagline, size=10.5, color=accent, bold=True)
        add_text(slide, 5.48, y + 0.55, 6.92, 0.45, detail, size=10.5, color=MUTED, line_spacing=1.2)
    add_rect(slide, 5.2, 6.42, 7.52, 0.38, PALE_TEAL, radius=0.05)
    add_text(slide, 5.4, 6.52, 7.15, 0.2, "加载 / 空态 / 错误 / 陈旧资料状态均在页面显式呈现", size=9.5, color=TEAL, bold=True)
    add_source(slide, "依据：docs/api-contract.md；frontend/src/pages/；docs/evidence/final-empty-volume-browser.json。")
    add_notes(
        slide,
        "页面不是按技术模块切，而是按用户任务切。七页为海域总览、观测数据、异常监测、海温预测、智能问数、数据管理和系统管理。"
        "截图来自最终空卷 E2E 后的真实浏览器；资料日 2026-01-07 明确标注为历史资料。"
    )

    # ----------------------------------------------------------- 04 data coverage
    slide = prs.slides.add_slide(blank)
    set_background(slide, CREAM)
    add_header(slide, "03 / 数据对象与规模", 4)
    add_title(
        slide,
        "173 个分析格点，190,819 条观测事实",
        "NOAA OISST v2.1 日尺度 0.25° 网格；按 stride=8 抽样后，展示间隔约 2°。",
    )
    add_rect(slide, 0.58, 2.12, 6.15, 4.42, WHITE, line=LINE, radius=0.03)
    add_rect(slide, 0.68, 2.22, 5.95, 3.22, RGBColor(0xF5, 0xFA, 0xFA), radius=0.02)
    add_picture_fit(slide, MEDIA / "dashboard-map.png", 0.72, 2.26, 5.87, 3.14)
    add_line(slide, 0.88, 5.62, 5.45, 5.62, LINE, 0.8)
    add_text(slide, 0.88, 5.74, 5.35, 0.22, "图：2026-01-07 格心海温（经纬度示意）", size=8.8, color=NAVY, bold=True)
    add_text(slide, 0.88, 6.02, 5.35, 0.38, "Natural Earth 1:110m 海岸线仅作定位；图例内嵌。\n空格为陆地或未通过质量检查，不是零摄氏度海水。", size=8.2, color=MUTED, line_spacing=1.35)
    add_metric(slide, 7.2, 2.12, 2.4, "173", "有效海洋格点\n270 个候选中剔除陆地/缺测", value_size=32)
    add_metric(slide, 9.85, 2.12, 2.4, "190,819", "条观测事实\n2023-01-01 — 2026-01-07", value_size=27)
    add_metric(slide, 7.2, 3.48, 2.4, "1,103", "个资料日\n日尺度连续历史", value_size=30)
    add_metric(slide, 9.85, 3.48, 2.4, "2°", "格点间距\n原生 0.25° 抽样", value_size=30)
    add_rect(slide, 7.2, 4.84, 5.2, 1.45, NAVY, radius=0.05)
    add_text(slide, 7.45, 5.03, 4.7, 0.3, "范围与含义", size=11, color=GOLD, bold=True)
    add_text(
        slide,
        7.45,
        5.37,
        4.7,
        0.7,
        "105–135°E / 5–40°N\nNOAA 网格分析 ≠ 物理测站；格点算术平均 ≠ 面积加权海域平均",
        size=10.2,
        color=WHITE,
        line_spacing=1.35,
    )
    add_source(slide, "数据库实测：SELECT min/max(longitude, latitude), count(DISTINCT point_id)；依据：docs/evidence/science.json。")
    add_notes(
        slide,
        "为什么只有这一块：导入边界是 105–135°E、5–40°N，原生 0.25° 每 8 格取样一次，所以地图格点间距约 2°。"
        "270 个候选格点去掉陆地和缺测后是 173 个。当前 190,819 条观测、1,103 个资料日。"
        "这几个数字来自真实数据库，不是 NOAA 全球产品的规模。"
    )

    # ------------------------------------------------------------- 05 architecture
    slide = prs.slides.add_slide(blank)
    set_background(slide, NAVY)
    add_header(slide, "04 / 总体架构", 5, dark=True)
    add_title(
        slide,
        "API 同步检测海洋热浪，worker 执行导入和预测",
        "API 在同一事务中保存热浪事件和审计记录，提交后返回检测摘要。独立 worker 从 PostgreSQL 领取任务并续租",
        dark=True,
    )

    def flow_box(x, y, w, h, title, detail, accent=False):
        add_rect(slide, x, y, w, h, NAVY_SOFT, line=LINE_DARK, radius=0.05)
        add_rect(slide, x, y, w, 0.06, TEAL_BRIGHT if accent else GOLD)
        add_text(slide, x + 0.18, y + 0.22, w - 0.36, 0.28, title, size=12.5, color=WHITE, bold=True)
        add_text(slide, x + 0.18, y + 0.62, w - 0.36, 0.32, detail, size=9.3, color=MUTED_DARK, line_spacing=1.1)

    flow_box(0.7, 2.2, 2.65, 1.05, "中文浏览器", "React / TypeScript")
    flow_box(3.95, 2.2, 2.7, 1.05, "FastAPI 业务接口", "同步评估阈值与检测海洋热浪")
    flow_box(7.2, 2.2, 2.7, 1.05, "PostgreSQL", "权威事实、运行与审计", True)
    flow_box(10.55, 2.2, 2.1, 1.05, "Alembic", "表 / 视图 / 触发器迁移")
    for x, arrow in ((3.36, "→"), (6.66, "→"), (9.92, "←")):
        add_text(slide, x, 2.6, 0.48, 0.22, arrow, size=18, color=TEAL_BRIGHT, align=PP_ALIGN.CENTER)
    flow_box(0.7, 3.88, 2.65, 1.05, "NOAA 公开资料", "OISST v2.1 / NetCDF / SHA-256")
    flow_box(3.95, 3.88, 2.7, 1.05, "独立 worker", "SKIP LOCKED / 心跳 / 租约")
    flow_box(7.2, 3.88, 2.7, 1.05, "后台任务", "导入、增量同步、单格预测与回测")
    add_text(slide, 3.36, 4.28, 0.48, 0.22, "→", size=18, color=TEAL_BRIGHT, align=PP_ALIGN.CENTER)
    add_text(slide, 6.66, 4.28, 0.48, 0.22, "→", size=18, color=TEAL_BRIGHT, align=PP_ALIGN.CENTER)
    add_line(slide, 8.55, 3.88, 8.55, 3.25, TEAL_BRIGHT, 1.8)
    flow_box(0.7, 5.56, 2.65, 1.05, "DeepSeek", "生成候选 SQL 与解释")
    flow_box(3.95, 5.56, 2.7, 1.05, "SQL 安全守卫", "AST / 显式视图白名单")
    flow_box(7.2, 5.56, 2.7, 1.05, "PostgreSQL 只读连接", "只读事务 / 5 秒 / 500 行")
    add_text(slide, 3.36, 5.96, 0.48, 0.22, "→", size=18, color=TEAL_BRIGHT, align=PP_ALIGN.CENTER)
    add_text(slide, 6.66, 5.96, 0.48, 0.22, "→", size=18, color=TEAL_BRIGHT, align=PP_ALIGN.CENTER)
    add_line(slide, 9.9, 6.08, 10.18, 6.08, TEAL_BRIGHT, 1.4)
    add_line(slide, 10.18, 6.08, 10.18, 2.72, TEAL_BRIGHT, 1.4)
    add_line(slide, 10.18, 2.72, 9.9, 2.72, TEAL_BRIGHT, 1.4)
    add_text(slide, 9.92, 2.61, 0.45, 0.22, "←", size=13, color=TEAL_BRIGHT, align=PP_ALIGN.CENTER)
    add_rect(slide, 10.55, 3.88, 2.1, 2.73, NAVY_SOFT, line=LINE_DARK, radius=0.05)
    add_text(slide, 10.78, 4.1, 1.65, 0.25, "运行参数", size=11, color=GOLD, bold=True)
    for i, (value, label) in enumerate(
        [
            ("2", "API worker"),
            ("1", "任务 worker"),
            ("15s", "心跳"),
            ("60s", "租约超时"),
            ("3", "最大尝试"),
        ]
    ):
        y = 4.55 + i * 0.38
        add_text(slide, 10.78, y, 0.5, 0.22, value, size=13, color=WHITE, bold=True, font=FONT_NUM)
        add_text(slide, 11.35, y + 0.03, 1.05, 0.2, label, size=8.4, color=MUTED_DARK)
    add_source(
        slide,
        "依据  FastAPI 热浪检测接口、后台任务分派代码与 Docker Compose 部署配置",
        dark=True,
    )
    add_notes(
        slide,
        "点击“运行海洋热浪检测”时，API 同步调用检测服务，把热浪事件和审计记录一起提交，再返回本次检测摘要。"
        "发起全海域回测时，页面先收到任务编号，随后轮询进度。独立 worker 用 SKIP LOCKED 领取任务，负责 NOAA 导入、增量同步、单格预测和全海域回测。"
        "Docker 运行 2 个 API 进程和 1 个任务进程。"
    )

    # ---------------------------------------------------------- 06 database design
    slide = prs.slides.add_slide(blank)
    set_background(slide, PAPER)
    add_header(slide, "05 / 数据库设计", 6)
    add_title(
        slide,
        "20 张表：事实、分析与责任分开",
        "12 张核心关系表 + 8 张阶段扩展表；字典与每日观测按第三范式组织。",
    )
    columns = [
        (
            "空间与事实",
            [
                "sea_areas",
                "monitoring_points",
                "data_sources",
                "import_runs",
                "observations",
            ],
            "业务键：point_id × observed_on × source_id",
        ),
        (
            "规则与分析",
            [
                "alert_rules → alerts",
                "forecast_runs → forecasts",
                "forecast_eval_runs → forecast_cell_metrics",
            ],
            "运行元信息与逐步结果分表，失败运行也保留",
        ),
        (
            "标准与治理",
            [
                "climatology_baselines",
                "climatology_daily_stats → mhw_events",
                "users → query_logs / audit_logs",
                "worker_jobs / ingestion_watermarks",
            ],
            "标准气候态、用户行为与任务状态独立保存",
        ),
    ]
    for index, (title, tables, note) in enumerate(columns):
        x = 0.58 + index * 4.12
        add_rect(slide, x, 2.18, 3.82, 3.75, WHITE, line=LINE, radius=0.04)
        add_text(slide, x + 0.25, 2.42, 3.25, 0.28, title, size=14.5, color=NAVY, bold=True)
        add_line(slide, x + 0.25, 2.82, x + 3.55, 2.82, LINE, 0.8)
        row_step = 0.50 if len(tables) >= 5 else 0.58
        for i, table in enumerate(tables):
            y = 3.02 + i * row_step
            add_rect(slide, x + 0.25, y, 0.09, 0.09, TEAL if index != 1 else GOLD, radius=0.5)
            add_text(slide, x + 0.46, y - 0.04, 3.05, 0.22, table, size=9.4, color=INK, font=FONT_MONO)
        add_text(slide, x + 0.25, 5.45, 3.3, 0.42, note, size=9.3, color=MUTED, line_spacing=1.2)
    add_rect(slide, 0.58, 6.12, 12.2, 0.58, PALE_TEAL, radius=0.04)
    add_text(
        slide,
        0.82,
        6.26,
        11.7,
        0.22,
        "第三范式用于字典与观测；预警保存触发时快照，预测保留 point_id / target_date 作为受控冗余，并由触发器校验。",
        size=9.8,
        color=TEAL,
        bold=True,
    )
    add_source(slide, "依据：docs/database-design.md；backend/app/models.py；docs/course-report.md 第五至七章（含 ER 图）。")
    add_notes(
        slide,
        "数据库设计从每日观测的最小粒度出发：一个格点、一天、一个来源就是一条事实，业务唯一键防止重复导入。"
        "海域、格点、来源、导入运行都被拆成字典或运行表；预警和预测是派生结果，不写回观测事实。"
        "需要主动说明两类受控冗余：预警保存触发时阈值和观测快照；预测结果保留 point_id 和 target_date，由触发器校验。"
    )

    # --------------------------------------------------------- 07 integrity/security
    slide = prs.slides.add_slide(blank)
    set_background(slide, CREAM)
    add_header(slide, "06 / 完整性与安全", 7)
    add_title(
        slide,
        "约束、触发器和只读角色共同守边界",
        "完整性不只写在接口里；即使绕过应用直接写数据库，也要被拒绝或纠正。",
    )
    constraints = [
        ("参照完整性", "FK 限制孤儿外键；历史资料与来源不随批量删除级联消失。", TEAL),
        ("域与唯一性", "CHECK 约束温度、步长、状态与时间；UNIQUE 保证观测、预警、预测幂等。", GOLD),
        ("触发器", "历史坐标不可移动；预测点位与目标日必须和运行一致。", RGBColor(0x7C, 0x60, 0x8B)),
        ("只读安全视图", "7 个 security_barrier 视图；不暴露用户、密码、审计详情或环境配置。", TEAL),
    ]
    for index, (title, detail, accent) in enumerate(constraints):
        x = 0.58 + (index % 2) * 3.18
        y = 2.22 + (index // 2) * 1.5
        add_rect(slide, x, y, 2.92, 1.22, WHITE, line=LINE, radius=0.05)
        add_rect(slide, x, y, 0.07, 1.22, accent)
        add_text(slide, x + 0.22, y + 0.18, 2.4, 0.25, title, size=11.5, color=NAVY, bold=True)
        add_text(slide, x + 0.22, y + 0.56, 2.48, 0.52, detail, size=9.3, color=MUTED, line_spacing=1.2)
    add_text(slide, 7.0, 2.2, 5.75, 0.28, "自然语言 SQL：模型只负责提出候选查询", size=13.5, color=NAVY, bold=True)
    steps = [
        ("01", "用户问题", "只提供问题、视图结构与最新资料日"),
        ("02", "DeepSeek", "生成候选 SQL 与解释，不接触数据库账号"),
        ("03", "AST 守卫", "拒绝写入、多语句、系统目录、越权表与危险函数"),
        ("04", "显式白名单", "7 个科学视图；嵌套 CTE 继续接受作用域检查"),
        ("05", "只读执行", "ocean_reader + 只读事务 + 5 秒 + 500 行"),
        ("06", "审计", "success / blocked / error 分别记录"),
    ]
    for i, (num, title, detail) in enumerate(steps):
        y = 2.62 + i * 0.67
        add_text(slide, 7.0, y, 0.35, 0.22, num, size=9, color=TEAL, bold=True, font=FONT_NUM)
        add_text(slide, 7.4, y - 0.02, 1.5, 0.22, title, size=10.5, color=NAVY, bold=True)
        add_text(slide, 8.9, y - 0.02, 3.75, 0.22, detail, size=9.2, color=MUTED)
        if i < len(steps) - 1:
            add_line(slide, 7.18, y + 0.23, 7.18, y + 0.56, LINE, 0.8)
    add_rect(slide, 7.0, 6.35, 5.7, 0.34, PALE_GOLD, radius=0.04)
    add_text(slide, 7.18, 6.43, 5.35, 0.2, "写操作请求在规划阶段被拒绝：Query 21，HTTP 400，审计 blocked", size=8.8, color=RGBColor(0x7A, 0x5A, 0x2C), bold=True)
    add_source(slide, "依据：docs/verification.md；docs/evidence/deepseek-real-call.json；docs/evidence/final-empty-volume-e2e.json。")
    add_notes(
        slide,
        "完整性有三道：接口 Pydantic、数据库约束、触发器。安全也有三层：AST 守卫、显式视图白名单、独立只读角色。"
        "DeepSeek 只看到问题、允许视图的结构和最新资料日，不拿到密码、用户表或写账号。写操作在规划阶段就被拒绝，Query 21 是 blocked，不是执行后失败。"
    )

    # ---------------------------------------------------------- 08 forecast and MHW
    slide = prs.slides.add_slide(blank)
    set_background(slide, NAVY)
    add_header(slide, "07 / 分析与评估", 8, dark=True)
    add_title(
        slide,
        "173/173 格点回测，2,546 个标准热浪事件",
        "统计预测按时间切分；海洋热浪以 1991–2020 Hobday 逐日气候态为基线。",
        dark=True,
    )
    add_text(slide, 0.72, 2.12, 5.9, 0.28, "全海域 horizon=3 回测：未加权 MAE / °C", size=11.5, color=MUTED_DARK)
    base_h = 2.55
    model_h = 2.35
    add_rect(slide, 1.0, 5.18 - base_h, 1.15, base_h, RGBColor(0x5C, 0x6E, 0x78), radius=0.04)
    add_rect(slide, 2.85, 5.18 - model_h, 1.15, model_h, TEAL_BRIGHT, radius=0.04)
    add_text(slide, 0.82, 5.25, 1.52, 0.3, "0.207756", size=16, color=WHITE, bold=True, font=FONT_NUM, align=PP_ALIGN.CENTER)
    add_text(slide, 2.67, 5.25, 1.52, 0.3, "0.191312", size=16, color=WHITE, bold=True, font=FONT_NUM, align=PP_ALIGN.CENTER)
    add_text(slide, 0.72, 5.64, 1.8, 0.28, "持续性基线", size=9.5, color=MUTED_DARK)
    add_text(slide, 2.58, 5.64, 1.8, 0.28, "选定模型", size=9.5, color=GOLD, bold=True)
    add_text(slide, 4.45, 3.0, 2.1, 0.7, "−7.9%", size=34, color=TEAL_BRIGHT, bold=True, font=FONT_NUM)
    add_text(slide, 4.45, 3.75, 2.0, 0.4, "相对基线", size=10, color=MUTED_DARK)
    add_line(slide, 0.72, 6.14, 6.25, 6.14, LINE_DARK, 0.8)
    add_text(slide, 0.72, 6.3, 5.9, 0.5, "173/173 完成 · 0 失败 · 4 进程\n最终空卷 E2E 评估耗时 911.887 秒", size=10.2, color=WHITE, line_spacing=1.3)
    for x, value, label in [
        (6.8, "63,318", "气候态行数\n173 × 366"),
        (8.95, "2,546", "标准热浪事件"),
        (11.1, "0", "降级格点"),
    ]:
        add_metric(slide, x, 2.18, 2.02, value, label, dark=True, accent=GOLD, value_size=27)
    add_rect(slide, 6.8, 3.62, 5.75, 2.08, NAVY_SOFT, line=LINE_DARK, radius=0.05)
    add_text(slide, 7.02, 3.84, 4.95, 0.25, "Hobday 规则", size=11, color=GOLD, bold=True)
    add_text(
        slide,
        7.02,
        4.18,
        5.05,
        1.2,
        "SST > 逐日 P90；至少 5 个超阈日；\n允许最多 2 个连续未超阈日桥接。\n无基线或短样本必须明确降级，不能输出“无热浪”。",
        size=10.2,
        color=WHITE,
        line_spacing=1.4,
    )
    add_text(
        slide,
        6.8,
        5.98,
        5.75,
        0.65,
        "MAE 是 173 个完成格点的未加权均值，不是面积加权；气候态是 NOC 派生 Hobday 产品，未独立重算上游百分位。",
        size=8.8,
        color=MUTED_DARK,
        line_spacing=1.25,
    )
    add_source(slide, "依据：docs/evidence/forecast-grid-eval.json；docs/evidence/climatology-mhw.json；docs/evidence/final-empty-volume-e2e.json。", dark=True)
    add_notes(
        slide,
        "预测部分要区分三个数字：173/173 是完成格点数；0.191312 是选定模型未加权 MAE；0.207756 是持续性基线，模型低约 7.9%。"
        "海洋热浪使用 1991–2020 的 63,318 行标准气候态，173 个点、366 日，按 Hobday 规则生成 2,546 个事件，0 降级。"
        "必须说明这不是面积加权平均，也不是业务化动力预报；气候态是 NOC 派生产品。"
    )

    # --------------------------------------------------------------- 09 DeepSeek
    slide = prs.slides.add_slide(blank)
    set_background(slide, PAPER)
    add_header(slide, "08 / 真实自然语言调用", 9)
    add_title(
        slide,
        "DeepSeek 已真实调用，写操作被拒绝",
        "校内网关 DeepSeek-V4.1-Flash；API 与浏览器均返回真实 SQL、结果和解释。",
        title_size=27,
    )
    add_rect(slide, 0.58, 2.14, 7.12, 4.55, WHITE, line=LINE, radius=0.03)
    add_picture_cover(slide, MEDIA / "ai-result.png", 0.67, 2.23, 6.94, 4.36)
    add_text(slide, 0.76, 6.4, 6.75, 0.2, "真实浏览器 Query #23：190,819 条，截止 2026-01-07，页面错误 0", size=8.6, color=MUTED)
    add_text(slide, 8.0, 2.15, 4.55, 0.26, "实测结果", size=10.5, color=TEAL, bold=True)
    add_metric(slide, 8.0, 2.52, 2.1, "3.105s", "API 端到端\nSQL 87.79 ms", value_size=25)
    add_metric(slide, 10.25, 2.52, 2.1, "6.944s", "浏览器端到端\nSQL 113.05 ms", value_size=25)
    add_metric(slide, 8.0, 3.82, 2.1, "190,819", "查询结果", value_size=24)
    add_metric(slide, 10.25, 3.82, 2.1, "2026-01-07", "资料截止", value_size=15)
    add_rect(slide, 8.0, 5.0, 4.4, 1.43, NAVY, radius=0.05)
    add_text(slide, 8.22, 5.2, 3.95, 0.24, "Query 20 / 23  success", size=10, color=TEAL_BRIGHT, bold=True)
    add_text(slide, 8.22, 5.53, 3.95, 0.24, "Query 21  blocked · HTTP 400", size=10, color=GOLD, bold=True)
    add_text(slide, 8.22, 5.86, 3.95, 0.35, "7 个允许视图  ·  500 行上限  ·  5 秒超时", size=9, color=WHITE)
    add_text(slide, 8.0, 6.58, 4.4, 0.35, "模型输出可能变化；证据不代表模型质量或对所有提示注入免疫。", size=8.2, color=MUTED, line_spacing=1.15)
    add_source(slide, "依据：docs/evidence/deepseek-real-call.json 与 deepseek-real-call-browser.json；模型名和审计记录均来自实际运行。")
    add_notes(
        slide,
        "这次不是夹具。Query 20 是 API 调用，3.105 秒；Query 23 是浏览器真实输入同一问题，6.944 秒；两条都返回 190,819 和 2026-01-07，审计 provider/model 都是 DeepSeek/DeepSeek-V4.1-Flash。"
        "Query 21 是删除请求，HTTP 400，在规划阶段被拒绝，审计 blocked，未生成 SQL，观测数仍未 190,819。"
        "模型通过校内网关调用，不是直接 api.deepseek.com；不能把一次成功说成全面基准。"
    )

    # ---------------------------------------------------------- 10 tests and E2E
    slide = prs.slides.add_slide(blank)
    set_background(slide, CREAM)
    add_header(slide, "09 / 测试与性能", 10)
    add_title(
        slide,
        "从单元测试到空卷 E2E，证据贯穿全链路",
        "代码、数据库、真实浏览器和 Docker 冷启动分别有可复查记录。",
    )
    metrics = [
        ("192 / 54", "后端 pytest / 前端 Vitest", "Ruff、Alembic、TypeScript、Vite、Prettier 通过"),
        ("65.861s", "空卷冷启动含镜像构建", "database / backend / worker / web 四服务 healthy"),
        ("189,608", "首次真实导入", "210.964 秒；三年 1,096 日"),
        ("1,211", "七天增量", "15.158 秒；最终 190,819 行 / 1,103 日"),
        ("173/173", "全海域回测", "0 失败；911.887 秒；selected MAE 0.191312°C"),
        ("0.076ms", "索引查询中位（历史对照）", "同事务禁用索引访问为 68.662ms"),
    ]
    for index, (value, title, detail) in enumerate(metrics):
        col = index % 3
        row = index // 3
        x = 0.58 + col * 4.12
        y = 2.16 + row * 1.83
        add_rect(slide, x, y, 3.8, 1.55, WHITE, line=LINE, radius=0.05)
        add_text(slide, x + 0.22, y + 0.17, 1.45, 0.36, value, size=22, color=TEAL if index != 5 else GOLD, bold=True, font=FONT_NUM)
        add_text(slide, x + 1.75, y + 0.18, 1.8, 0.28, title, size=9.3, color=NAVY, bold=True)
        add_text(slide, x + 0.22, y + 0.72, 3.35, 0.55, detail, size=8.5, color=MUTED, line_spacing=1.2)
    add_rect(slide, 0.58, 5.98, 12.2, 0.58, NAVY, radius=0.04)
    add_text(
        slide,
        0.82,
        6.12,
        11.7,
        0.22,
        "最终浏览器：七页桌面 + 七页 390px，10 项工作流，页面错误 0；CSV、热浪、权限探针与 pg_dump/pg_restore 均通过。",
        size=9.8,
        color=WHITE,
        bold=True,
    )
    add_source(slide, "E2E：docs/evidence/final-empty-volume-e2e.json；浏览器：final-empty-volume-browser.json；索引对照为 2026-10-26 历史实验。")
    add_notes(
        slide,
        "测试证据分层：192 项后端、54 项前端；最终空卷 E2E 的四服务冷启动 65.861 秒，首次导入 189,608 行用 210.964 秒，七天增量 1,211 行用 15.158 秒。"
        "全海域回测 173/173、0 失败、911.887 秒。索引 0.076ms 对 68.662ms 是特定查询的历史对照，不能外推成所有接口性能。"
        "浏览器最终是七页桌面和七页 390px，页面错误 0；CSV 导出、热浪、权限和备份恢复都在同一轮 E2E 里验证。"
    )

    # ------------------------------------------------------- 11 reliability/boundaries
    slide = prs.slides.add_slide(blank)
    set_background(slide, NAVY)
    add_header(slide, "10 / 可靠性与边界", 11, dark=True)
    add_title(
        slide,
        "能接管失败任务，也不把边界说成能力",
        "数据库租约让任务可恢复；科学口径和数据年龄仍需如实说明。",
        dark=True,
    )
    add_text(slide, 0.72, 2.12, 5.9, 0.26, "故障注入：SIGKILL worker", size=10.5, color=GOLD, bold=True)
    steps = [
        ("56 / 173", "任务执行中\n强制终止 worker", TEAL_BRIGHT),
        ("60s", "租约到期\n另一个 worker 接管", GOLD),
        ("attempt 2", "只补完剩余格点\n无重复预测", TEAL_BRIGHT),
        ("173 / 173", "最终完成\n0 失败", GOLD),
    ]
    for index, (value, label, accent) in enumerate(steps):
        x = 0.72 + index * 1.48
        add_rect(slide, x, 2.55, 1.26, 1.25, NAVY_SOFT, line=LINE_DARK, radius=0.05)
        add_text(slide, x + 0.1, 2.72, 1.06, 0.28, value, size=13, color=accent, bold=True, font=FONT_NUM, align=PP_ALIGN.CENTER)
        add_text(slide, x + 0.1, 3.13, 1.06, 0.45, label, size=8.3, color=WHITE, line_spacing=1.15, align=PP_ALIGN.CENTER)
        if index < len(steps) - 1:
            add_text(slide, x + 1.26, 3.0, 0.22, 0.22, "›", size=16, color=TEAL_BRIGHT, align=PP_ALIGN.CENTER)
    add_text(slide, 0.72, 4.18, 5.9, 0.25, "备份与恢复", size=10.5, color=GOLD, bold=True)
    add_text(
        slide,
        0.72,
        4.55,
        5.85,
        0.8,
        "最终 dump 3,197,724 字节，SHA-256 f92b9019…；\n恢复后观测、任务、预测、事件、气候态与迁移版本一致。",
        size=10.2,
        color=WHITE,
        line_spacing=1.35,
    )
    add_text(slide, 7.0, 2.12, 5.7, 0.26, "必须主动说明的边界", size=10.5, color=GOLD, bold=True)
    boundaries = [
        ("历史资料", "截止 2026-01-07，不是实时海况；相对答辩日已陈旧。"),
        ("未加权汇总", "173 格 MAE 是未加权均值，不代表面积加权海域平均。"),
        ("球面近似", "Haversine 使用平均地球半径，不是椭球测地线或 PostGIS。"),
        ("第三方派生", "Hobday 气候态来自 NOC 派生数据，上游百分位未独立重算。"),
    ]
    for index, (title, detail) in enumerate(boundaries):
        y = 2.58 + index * 0.94
        add_rect(slide, 7.0, y, 5.7, 0.76, NAVY_SOFT, line=LINE_DARK, radius=0.04)
        add_text(slide, 7.2, y + 0.14, 1.35, 0.22, title, size=10.2, color=TEAL_BRIGHT, bold=True)
        add_text(slide, 8.55, y + 0.14, 3.95, 0.28, detail, size=8.5, color=MUTED_DARK, line_spacing=1.1)
    add_text(slide, 7.0, 6.28, 5.6, 0.3, "下一步：冻结版本 · 补录个人信息 · 完成 8–10 分钟演示录像", size=9.2, color=GOLD, bold=True)
    add_source(slide, "依据：docs/evidence/worker-fault-recovery.json；final-empty-volume-e2e.json；README.md 与报告保留限制。", dark=True)
    add_notes(
        slide,
        "可靠性用故障注入证明：任务执行到 56/173 时强杀 worker，租约 60 秒后 attempt 2 接管，最终 173/173 且不重复。"
        "备份 dump 约 3.20MB，恢复后各类计数和迁移版本一致。"
        "同时必须主动说边界：数据是历史资料、MAE 未加权、Haversine 不是 PostGIS、气候态是第三方派生。最后两项交付动作是冻结版本和个人信息/录像。"
    )

    # --------------------------------------------------------------- 12 closing
    slide = prs.slides.add_slide(blank)
    set_background(slide, PAPER)
    add_header(slide, "11 / 结论", 12)
    add_title(
        slide,
        "一套能运行、能解释、能复查的课程设计",
        "数据库不是页面的附件，而是事实、约束、分析记录与安全边界共同落地的地方。",
        title_size=27,
    )
    pillars = [
        ("01", "数据库是事实源", "20 张表、业务唯一键、外键/CHECK、复合索引和触发器，让观测与派生结果分开保存。", TEAL),
        ("02", "边界先于模型", "DeepSeek 只生成候选 SQL；AST、七个安全视图和独立只读角色掌握执行权。", GOLD),
        ("03", "证据先于结论", "真实导入、173/173 回测、2,546 个热浪事件、DeepSeek 真实调用和空卷 E2E 均可复查。", RGBColor(0x7C, 0x60, 0x8B)),
    ]
    for index, (num, title, detail, accent) in enumerate(pillars):
        x = 0.58 + index * 4.12
        add_rect(slide, x, 2.2, 3.82, 2.68, WHITE, line=LINE, radius=0.05)
        add_text(slide, x + 0.28, 2.45, 0.38, 0.25, num, size=10, color=accent, bold=True, font=FONT_NUM)
        add_text(slide, x + 0.28, 2.82, 3.2, 0.32, title, size=15.5, color=NAVY, bold=True)
        add_text(slide, x + 0.28, 3.35, 3.2, 1.1, detail, size=10.2, color=MUTED, line_spacing=1.45)
    add_rect(slide, 0.58, 5.22, 12.2, 0.78, NAVY, radius=0.04)
    add_text(
        slide,
        0.84,
        5.4,
        11.6,
        0.4,
        "交付：源码  ·  24 页课程设计报告  ·  12 页期末答辩 PPT  ·  证据文件  ·  运行说明  ·  谢谢，欢迎提问",
        size=12,
        color=WHITE,
        bold=True,
    )
    add_text(
        slide,
        0.58,
        6.25,
        8.0,
        0.48,
        "AI 辅助披露：AI 用于代码、文档和图表草拟；提交者负责理解、运行、复核与最终提交。\n观测、模型指标和外部调用均以保存证据为准，不把生成内容当作实验结果。",
        size=8.5,
        color=MUTED,
        line_spacing=1.25,
    )
    add_text(
        slide,
        9.0,
        6.18,
        3.5,
        0.55,
        "易潇  ·  2453783\n2026-12-13",
        size=10,
        color=NAVY,
        align=PP_ALIGN.RIGHT,
        line_spacing=1.25,
    )
    add_source(slide, "依据：README.md；TASKS.md；docs/verification.md；docs/evidence/ 目录。")
    add_notes(
        slide,
        "最后收束到三点：数据库是事实源；安全边界先于模型；证据先于结论。"
        "本项目最值得讲的不是页面数量，而是把约束、任务、审计和科学边界都落到了可复查的数据结构中。"
        "提交者仍需补班级、指导教师和完整演示录像；报告和 PPT 中的 AI 辅助使用已披露，所有数字与运行结果以证据文件为准。"
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUTPUT)
    print(f"Saved {OUTPUT} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build()
