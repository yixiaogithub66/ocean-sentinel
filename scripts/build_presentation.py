"""Build the evidence-bound Ocean Sentinel deck as one offline HTML file.

Run: python scripts/build_presentation.py [--qa]
Authoring dependencies: fonttools[woff], Pillow; QA additionally uses Playwright
and the locally installed Microsoft Edge. Original screenshots remain unchanged.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import html
import json
import os
import re
from io import BytesIO
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "presentation" / "海温智测-应用系统开发.html"
SKILL = Path(os.environ["USERPROFILE"]) / ".codex" / "skills" / "frontend-slides"
FONT_DIR = Path(os.environ["LOCALAPPDATA"]) / "html-to-pptx" / "fonts"
NAVY, MINT, INK, MUTED, PALE, BORDER = "#082f40", "#45d5be", "#123441", "#56717a", "#eef5f3", "#cfdedc"
SLIDES: list[str] = []
EDIT_ID = 0


def text(x: int, y: int, w: int, value: str, size: int = 32, *, color: str = "", weight: int = 400,
         h: int | None = None, cls: str = "", align: str = "left") -> str:
    """One independently editable block; never mixes metric and label sizes."""
    global EDIT_ID
    EDIT_ID += 1
    styles = f"left:{x}px;top:{y}px;width:{w}px;font-size:{size}px;font-weight:{weight};text-align:{align};"
    if color:
        styles += f"color:{color};"
    if h:
        styles += f"height:{h}px;"
    return f'<p class="txt {cls}" data-edit-id="t{EDIT_ID:04d}" style="{styles}">{html.escape(value)}</p>'


def box(x: int, y: int, w: int, h: int, fill: str = PALE, border: str = "", cls: str = "") -> str:
    edge = f"border:1px solid {border};" if border else ""
    return f'<div class="shape {cls}" aria-hidden="true" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{fill};{edge}"></div>'


def line(x: int, y: int, w: int, h: int = 2, color: str = BORDER) -> str:
    return box(x, y, w, h, color)


def image(path: str, crop: tuple[int, int, int, int], x: int, y: int, w: int, h: int, alt: str) -> str:
    source = Image.open(ROOT / path).convert("RGB").crop(crop)
    stream = BytesIO()
    source.save(stream, format="PNG", optimize=True)
    data = base64.b64encode(stream.getvalue()).decode("ascii")
    return f'<img class="picture" src="data:image/png;base64,{data}" alt="{html.escape(alt)}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'


def header(number: int, title: str, lead: str, dark: bool = False) -> str:
    muted = "#abc7cf" if dark else MUTED
    return (text(100, 48, 1450, f"OCEAN SENTINEL  /  应用系统开发  /  {number:02d}", 24, color=muted)
            + line(100, 96, 1720, 1, "#355866" if dark else BORDER)
            + text(100, 122, 1720, title, 62, weight=700)
            + text(100, 220, 1720, lead, 32, color=muted))


def footer(source: str, dark: bool = False) -> str:
    return line(100, 980, 1720, 1, "#355866" if dark else BORDER) + text(100, 1000, 1720, source, 22, color="#a8c4cc" if dark else MUTED)


def slide(number: int, body: str, *, dark: bool = False, notes: str = "") -> None:
    note = html.escape(notes).replace("--", "—")
    SLIDES.append(f'<section class="slide {"dark" if dark else "light"} {"active visible" if number == 1 else ""}" data-slide="{number}" aria-label="第{number}页"><!-- SPEAKER NOTES / EVIDENCE: {note} -->{body}<aside class="speaker-notes" hidden>{html.escape(notes)}</aside></section>')


def bullet(x: int, y: int, w: int, title: str, detail: str, *, dark: bool = False, h: int = 98) -> str:
    return (box(x, y + 10, 5, 27, MINT if dark else "#188c80")
            + text(x + 25, y, w - 25, title, 33, weight=700)
            + text(x + 25, y + 54, w - 25, detail, 30, color="#b8d0d7" if dark else MUTED, h=h))


def entity(x: int, y: int, name: str, detail: str) -> str:
    return box(x, y, 350, 124, "#f5f9f8", BORDER) + box(x, y, 6, 124, "#188c80") + text(x + 20, y + 15, 316, name, 27, weight=700) + text(x + 20, y + 66, 316, detail, 25, color=MUTED)


def make_slides() -> None:
    # === 01 / SELECTED C COVER ===
    cover_art = '''<svg class="cover-art" viewBox="0 0 840 614" aria-hidden="true"><defs><pattern id="ocean-grid" width="72" height="72" patternUnits="userSpaceOnUse"><path d="M72 0H0V72" fill="none" stroke="#86b6c4" stroke-width=".65" opacity=".18"/></pattern></defs><rect width="840" height="614" fill="url(#ocean-grid)"/><g fill="none" stroke="#45d5be" stroke-width="1.5"><path opacity=".15" d="M204 0C307 7 251 93 350 138S586 122 669 214S650 438 819 516"/><path opacity=".22" d="M158 0C266 38 220 133 315 182S539 153 618 241S614 456 775 546"/><path opacity=".35" d="M109 12C215 77 185 173 276 223S492 192 568 279S572 483 729 576"/><path opacity=".47" d="M57 55C166 120 143 210 232 259S440 237 515 321S529 516 678 612"/><path opacity=".65" d="M10 97C115 163 101 247 189 297S390 277 463 359S486 551 630 614"/><path opacity=".43" d="M0 163C68 204 59 289 143 338S338 321 409 402S443 585 580 614"/><path opacity=".26" d="M0 250C19 249 16 331 99 380S288 365 359 445S403 623 532 614"/><path opacity=".14" d="M0 390C20 390 25 407 55 421S238 407 306 486S360 607 483 614"/></g><g stroke="#a2d6dc" stroke-width="1" opacity=".55"><path d="M679 81h24m-12-12v24M218 483h24m-12-12v24M484 152h24m-12-12v24"/></g></svg>'''
    b = text(100, 70, 1200, "OCEAN SENTINEL", 27, color=MINT, weight=700, cls="tracked")
    b += text(1430, 75, 390, "NOAA OISST v2.1", 23, color="#b3ccd4", align="right") + line(100, 137, 1720, 1, "#355866")
    b += cover_art + box(68, 279, 5, 65, MINT)
    b += text(100, 260, 1050, "海温智测", 166, weight=700, cls="reveal")
    b += text(100, 482, 1050, "OCEAN SENTINEL", 48, color=MINT, weight=700, cls="tracked reveal")
    b += text(100, 585, 1220, "基于 AI-SQL 的海洋表面温度监测系统", 34, color="#d3e6ea", cls="reveal")
    b += line(100, 774, 1720, 1, "#355866")
    for x, value, label, width in [(100, "189,608", "条 NOAA 真实资料记录", 520), (720, "173", "个有效海洋分析格心", 430), (1260, "2023—2025", "连续 1,096 日", 560)]:
        b += text(x, 802, width, value, 67, weight=700, color=MINT if value == "173" else "#f1f8fa")
        b += text(x, 896, width, label, 25, color="#abc7cf")
    b += text(100, 1000, 1100, "数据库系统原理课程设计 · 应用系统开发", 23, color="#a8c4cc")
    b += text(1270, 1000, 550, "NOAA 日分析格点 · 中国近海", 22, color="#a8c4cc", align="right")
    slide(1, b, dark=True, notes="来源：docs/evidence/science.json；docs/verification.md。2026-10-26历史验收资料规模：189608行、173个海洋分析格心、2023—2025连续1096日。NOAA OISST是网格分析产品，不是实体测站观测。封面等值线纯装饰，无观测含义。")

    # === 02 / WORKFLOWS AND ROLES ===
    b = header(2, "七个页面，串起查看到分析的完整流程", "让用户找到资料、理解变化，并保存每次分析的依据。")
    b += image("docs/media/01-dashboard.png", (0, 0, 1440, 800), 100, 310, 1110, 617, "历史验收海域总览界面局部，包含导航、资料日期、指标和海温空间分布")
    b += box(100, 934, 1110, 39, "#e5efec") + text(120, 938, 1070, "历史验收界面 · 2026-10-26", 23, color=MUTED)
    b += bullet(1280, 318, 540, "查看者", "海域总览、观测筛选、单点时序与 CSV 导出。", h=130)
    b += bullet(1280, 520, 540, "分析者", "确认预警、运行预测，使用自然语言或安全 SQL 问数。", h=145)
    b += bullet(1280, 740, 540, "管理员", "维护用户、格心、规则与数据导入；后端统一校验权限。", h=145)
    b += footer("依据：api-contract.md（接口与角色契约）；01-dashboard.png（历史真实界面）")
    slide(2, b, notes="七页：海域总览、观测数据、异常监测、海温预测、智能问数、数据管理、系统管理。接口统一使用鉴权和角色校验。截图docs/media/01-dashboard.png裁切保留真实导航与总览，不代表今日重新验收。")

    # === 03 / EDITABLE ARCHITECTURE ===
    b = header(3, "分层实现，由本地 PostgreSQL 保存业务事实", "本地模块化单体便于复现；前后端通过独立 API 契约协作。")
    for x, w, title, subtitle in [(100, 420, "浏览器", "React + TypeScript + Vite"), (650, 610, "应用服务", "FastAPI + Pydantic"), (1390, 430, "权威数据库", "PostgreSQL 17")]:
        b += box(x, 330, w, 370, "#f0f6f4", BORDER) + box(x, 330, w, 7, "#188c80")
        b += text(x + 28, 365, w - 56, title, 38, weight=700) + text(x + 28, 430, w - 56, subtitle, 28, color="#188c80")
    b += text(128, 496, 364, "中文交互 · 分页筛选", 31) + text(128, 552, 364, "时序图 · 空间视图", 31) + text(128, 608, 364, "加载 / 空态 / 错误状态", 28, color=MUTED)
    for y, v in [(496, "API 契约与输入验证"), (552, "身份认证与角色权限"), (608, "SQLAlchemy 2 + Alembic")]:
        b += text(678, y, 554, v, 31)
    b += text(1418, 496, 374, "12 张业务表", 32, weight=700) + text(1418, 552, 374, "5 个安全语义视图", 31) + text(1418, 608, 374, "2 个完整性触发器", 31)
    b += text(548, 470, 90, "→", 48, color="#188c80", align="center") + text(1285, 470, 90, "→", 48, color="#188c80", align="center")
    b += text(542, 540, 102, "JSON", 22, color=MUTED, align="center") + text(1274, 540, 113, "事务", 22, color=MUTED, align="center")
    for x, title, detail in [(100, "NOAA 公开资料", "真实海温日分析资料，经校验后导入。"), (990, "DeepSeek 模型接口", "生成候选 SQL；数据库访问由应用控制。")]:
        b += box(x, 770, 830, 150, "#ffffff", BORDER) + text(x + 28, 790, 774, title, 33, weight=700) + text(x + 28, 849, 774, detail, 29, color=MUTED)
    b += text(678, 660, 554, "会话与事务管理 · 迁移版本化", 25, color=MUTED)
    b += footer("依据：architecture.md；api-contract.md（架构与外部接口边界）")
    slide(3, b, notes="来源docs/architecture.md与docs/api-contract.md。浏览器仅经FastAPI访问业务数据；NOAA导入与DeepSeek候选SQL均由应用编排。ORM请求级会话与迁移分工不同。PostgreSQL为权威存储，无SQLite生产回退。架构所有文字和矩形为普通HTML，可转为独立PPT对象。")

    # === 04 / TWELVE-ENTITY RELATIONSHIP MODEL ===
    b = header(4, "十二张表，分开保存事实、规则与分析运行", "字典与观测按第三范式组织；派生结果的受控冗余由数据库约束。")
    # Orthogonal connectors are ordinary editable rectangles and relation labels.
    for x, y, w, h in [(450, 368, 100, 2), (900, 368, 100, 2), (1350, 368, 100, 2), (1624, 424, 2, 76), (1398, 560, 52, 2), (1398, 400, 2, 160), (1350, 400, 50, 2), (725, 424, 2, 76), (450, 560, 100, 2), (1174, 624, 2, 76), (450, 760, 100, 2), (274, 824, 2, 46), (274, 868, 1351, 2), (1624, 824, 2, 46)]:
        b += line(x, y, w, h, "#8faeab")
    for x, y in [(465, 328), (915, 328), (1640, 444), (740, 444), (465, 520), (1190, 644), (465, 720), (760, 836)]:
        b += text(x, y, 85, "1—N", 22, color="#188c80")
    b += text(1362, 328, 85, "N—1", 22, color="#188c80")
    for x, y, name, detail in [
        (100, 300, "sea_areas", "海域字典 · id / code"), (550, 300, "monitoring_points", "格心 · area_id FK"),
        (1000, 300, "observations", "事实 · point / source FK"), (1450, 300, "data_sources", "来源 · URL / 产品说明"),
        (100, 500, "alert_rules", "规则 · 阈值 / 运算符"), (550, 500, "alerts", "事件 · point / rule / obs"),
        (1000, 500, "forecast_runs", "point_id FK · 模型 / 指标"), (1450, 500, "import_runs", "批次 · source_id FK"),
        (100, 700, "users", "身份 · 角色 / 账户状态"), (550, 700, "query_logs", "问数日志 · user_id FK"),
        (1000, 700, "forecasts", "逐步结果 · run_id FK"), (1450, 700, "audit_logs", "管理审计 · user_id FK")]:
        b += entity(x, y, name, detail)
    b += text(100, 905, 840, "观测事实：格心 × 资料日 × 来源", 31, weight=700)
    b += text(1000, 905, 820, "预测格心 / 目标日冗余：触发器保持一致", 29, color=MUTED)
    b += footer("依据：database-design.md；models.py；Alembic 迁移。图示部分主要关系；省略辅助用户外键及部分格心关联。")
    slide(4, b, notes="12表核心ER，依据docs/database-design.md和backend/app/models.py。主要FK：sea_areas→monitoring_points；monitoring_points→observations/alerts/forecast_runs；data_sources→observations/import_runs；import_runs→observations；alert_rules→alerts；observations→alerts；forecast_runs→forecasts；users→query_logs/audit_logs。为可读性省略用户创建/确认FK及forecasts.point_id冗余FK。forecasts.point_id、target_date存在受控冗余，不声称全部表严格满足3NF。")

    # === 05 / IMPORT, INTEGRITY AND IDEMPOTENCY ===
    b = header(5, "每次导入有来源，每条事实有完整性约束", "将“可追溯、可重导、失败可恢复”落实到数据模型与事务边界。")
    steps = ["获取资料", "校验来源与范围", "解析与缺失检查", "资料事务写入", "保存状态与清单"]
    for i, label in enumerate(steps):
        x = 100 + i * 350
        b += box(x, 313, 300, 105, "#e8f3ef", BORDER) + text(x + 18, 345, 264, label, 29, weight=700, align="center")
        if i < 4:
            b += text(x + 307, 339, 39, "→", 35, color="#188c80", align="center")
    b += bullet(100, 476, 800, "来源清单", "原生 0.25°；stride=8 后间隔 2°。保留 URL、获取时间、SHA-256 与计数。", h=130)
    b += bullet(100, 668, 800, "业务事实粒度", "UNIQUE(point_id, observed_on, source_id)；ON CONFLICT 支持重复导入。", h=120)
    b += bullet(1010, 476, 810, "完整性保护", "FK / CHECK 保护关系和取值；触发器保护历史坐标和预测跨表一致性。", h=130)
    b += bullet(1010, 668, 810, "明确事务边界", "资料写入失败则回滚；独立提交 failed 运行和错误原因，避免半批数据。", h=130)
    b += line(100, 839, 1720, 1, BORDER)
    for x, value, label, width in [(100, "0", "重导一天新增", 450), (700, "173", "跳过的有效重复记录", 510), (1320, "97", "陆地或缺温，不属重复", 500)]:
        b += text(x, 855, width, value, 54, color="#188c80", weight=700) + text(x + 130, 875, width - 130, label, 27, color=MUTED)
    b += footer("依据：science.json；verification.md（2026-10-26 重导实测）；database-design.md")
    slide(5, b, notes="来源docs/evidence/science.json、docs/verification.md和docs/database-design.md。原生0.25度网格抽样stride8形成2度展示间隔。一天重导0插入、173条有效重复；额外97条陆地或缺温，不能计作有效重复。来源provenance含URL/sha256/fetched_at。资料事务与运行状态独立提交，失败持久化。")

    # === 06 / TRACEABLE ALERTS AND FORECASTS ===
    b = header(6, "异常与预测，接入同一套可追溯分析流程", "默认预警按提供方距平阈值触发；预测保存运行状态、方法、指标与逐步结果。")
    b += image("docs/media/02-forecast.png", (260, 390, 1420, 1070), 100, 318, 1050, 616, "历史验收预测页面局部：模型和基线MAE、资料截止日、历史与预测图")
    b += box(100, 934, 1050, 43, "#e5efec") + text(120, 940, 1010, "历史验收界面 · 2026-10-26 · 1—3 日统计外推", 22, color=MUTED)
    b += text(1220, 315, 600, "先按时间划分，再选择模型", 33, weight=700)
    for y, n, label, detail in [(378, "60%", "训练", "拟合候选模型"), (451, "20%", "验证", "选模型与校准区间"), (524, "20%", "测试", "仅报告最终性能")]:
        b += box(1220, y, 123, 52, "#e6f1ec") + text(1230, y + 4, 103, n, 30, color="#188c80", weight=700, align="center")
        b += text(1365, y + 4, 110, label, 30, weight=700) + text(1473, y + 4, 347, detail, 28, color=MUTED)
    b += text(1220, 622, 600, "三步长平均测试 MAE / °C", 28, color=MUTED)
    b += text(1220, 668, 290, "0.3080", 66, color="#188c80", weight=700) + text(1540, 668, 280, "0.3513", 66, weight=700)
    b += text(1220, 760, 290, "选定模型", 27, color=MUTED) + text(1540, 760, 280, "持续性基线", 27, color=MUTED)
    b += text(1220, 834, 600, "示范格心：29.125°N、123.125°E。\n仅此单格心的历史回测证据。", 28, color=MUTED, h=100)
    b += footer("依据：science.json；02-forecast.png。目标为资料末日后 1—3 日；阈值预警不等于海洋热浪识别。")
    slide(6, b, notes="来源docs/evidence/science.json、docs/media/02-forecast.png。2026-10-26历史验收。单格心29.125N123.125E，按时间60/20/20分割，验证选模，测试评估。三步长测试MAE等权均值：模型0.3080°C、持续性基线0.3513°C。预测是以资料末日为原点的1—3日统计外推，不等同动力海洋预报；默认预警按提供方距平阈值触发，系统也支持SST规则；阈值预警不等同基于长期气候态的海洋热浪识别。")

    # === 07 / EDITABLE SECURITY PIPELINE ===
    b = header(7, "自然语言进入数据库前，先通过多层查询防线", "模型负责生成候选 SQL；允许查什么、如何执行，由应用与数据库共同控制。", True)
    names = ["用户问题", "DeepSeek", "AST 校验", "安全视图", "只读事务", "结果与审计"]
    details = ["明确分析意图", "候选 SQL", "语句 / 作用域", "显式白名单", "ocean_reader", "行数与截断"]
    for i, (name, detail) in enumerate(zip(names, details, strict=True)):
        x = 100 + i * 291
        b += box(x, 318, 264, 126, "#103d4e", "#416370") + text(x + 14, 338, 236, name, 31, weight=700, align="center") + text(x + 14, 390, 236, detail, 24, color="#abc7cf", align="center")
        if i < 5:
            b += text(x + 264, 355, 27, "→", 23, color=MINT, align="center")
    b += text(100, 490, 800, "只向模型暴露五个语义视图", 34, weight=700)
    for y, value in [(553, "v_observations · v_latest_observations"), (604, "v_alerts · v_forecasts · v_area_daily")]:
        b += text(100, y, 830, value, 29, color="#b9ddd9")
    b += text(100, 672, 830, "拒绝写入、系统目录与越界表引用；\n校验函数、嵌套作用域及语句类型。", 30, color="#bad0d7", h=104)
    b += bullet(1030, 490, 790, "独立数据库权限", "ocean_reader 只获视图 SELECT；事务只读。", dark=True, h=90)
    b += bullet(1030, 652, 790, "执行资源有上限", "5 秒语句超时；最多 500 行，明确标记截断。", dark=True, h=90)
    b += box(100, 810, 1720, 145, "#123f50", "#416370")
    b += text(124, 825, 1280, "真实自然语言联调：数据库共有多少条海温观测记录？", 29, color="#d8e9ec")
    b += text(124, 879, 1325, "SELECT COUNT(*) AS total_count FROM v_observations", 30, color=MINT)
    b += text(1480, 845, 310, "189,608", 53, color=MINT, weight=700, align="right")
    b += footer("依据：system-verification.json；query-security.json。独立角色探针：用户表 42501；写入 25006。", True)
    slide(7, b, dark=True, notes="来源docs/evidence/system-verification.json、docs/evidence/query-security.json。自然语言真实联调问题：数据库共有多少条海温观测记录？SQL SELECT COUNT(*) AS total_count FROM v_observations返回189608。独立数据库角色探针：用户表SELECT被42501拒绝，写入被25006拒绝。现有03-ai-query.png仅为manual安全SQL界面，未用于本页，不冒充模型调用截图。全部流程矩形、文字、连线为可编辑HTML。")

    # === 08 / QUERY PLAN AND BOUNDED BENCHMARK ===
    b = header(8, "索引顺序由查询条件决定，用执行计划验证", "实际场景：单格心、最近 90 日、按资料日排序。")
    b += box(100, 312, 840, 348, "#edf4f1", BORDER) + text(128, 332, 784, "实际 SQL", 28, color="#188c80", weight=700)
    for i, v in enumerate(["SELECT observed_on, sst", "FROM observations", "WHERE point_id = 1", "  AND observed_on >= DATE '2025-10-03'", "ORDER BY observed_on;"]):
        b += text(128, 390 + i * 48, 784, v, 29, cls="code")
    b += text(1030, 314, 790, "7 次热缓存执行 · 中位数", 31, color=MUTED)
    b += text(1030, 375, 350, "0.076", 76, color="#188c80", weight=700) + text(1430, 375, 390, "68.662", 76, weight=700)
    b += text(1030, 483, 350, "ms · 正常规划器", 28, color=MUTED) + text(1430, 483, 390, "ms · 禁用索引对照", 28, color=MUTED)
    b += text(1030, 566, 790, "189,608 行真实资料；对照仅在事务内\n禁用索引访问，其他条件保持一致。", 30, color=MUTED, h=108)
    b += text(100, 716, 850, "正常规划器命中", 33, weight=700)
    b += text(100, 773, 850, "ix_observations_point_date", 31, color="#188c80")
    b += text(100, 830, 850, "Bitmap Index Scan → Bitmap Heap Scan", 29, cls="code") + text(100, 878, 850, "→ Sort（按 observed_on 排序）", 29, cls="code")
    b += text(1030, 716, 790, "顺序不同，服务的过滤条件不同", 33, weight=700)
    b += text(1030, 776, 790, "(point_id, observed_on)：单点时序。\n(observed_on, point_id)：按日期检索。", 30, color=MUTED, h=110)
    b += text(1030, 897, 790, "这是特定查询的执行耗时，不是全系统响应时间。", 27, color="#8b6244")
    b += footer("依据：query-benchmark.json（2026-10-26 实验）。数值不代表普遍加速比例。")
    slide(8, b, notes="来源docs/evidence/query-benchmark.json。189608行真实数据，point_id1、observed_on>=2025-10-03并排序。7次热缓存正常规划器执行中位0.076ms；事务内禁用索引访问对照68.662ms。正常计划Bitmap Index Scan(ix_observations_point_date)→Bitmap Heap Scan→Sort。索引顺序根据前导过滤列确定。不得将本实验解释为全部接口响应时间或普遍加速比例。")

    # === 09 / RELEASE EVIDENCE ===
    b = header(9, "验收覆盖代码、真实接口、浏览器与数据恢复", "以下数字均引用 2026-10-26 发布验收记录，可回到证据文件复查。")
    for x, y in [(100, 315), (990, 315), (100, 640), (990, 640)]:
        b += box(x, y, 830, 278, "#f1f6f4", BORDER)
    b += text(128, 337, 774, "代码与数据库检查", 34, weight=700)
    b += text(128, 400, 190, "95", 72, color="#188c80", weight=700) + text(365, 400, 190, "16", 72, color="#188c80", weight=700)
    b += text(128, 499, 210, "后端测试", 27, color=MUTED) + text(365, 499, 210, "前端测试", 27, color=MUTED)
    b += text(590, 417, 310, "Ruff / TypeScript\n构建 / 迁移一致性", 27, color=MUTED, h=100)
    b += text(1018, 337, 774, "真实浏览器主流程", 34, weight=700)
    b += text(1018, 408, 160, "7", 72, color="#188c80", weight=700) + text(1180, 429, 600, "个页面完成验证", 32)
    b += text(1018, 510, 774, "桌面与 390px 视口均无页面横向溢出。", 29, color=MUTED)
    b += text(128, 662, 774, "认证接口负载", 34, weight=700)
    b += text(128, 723, 350, "88.76", 65, color="#188c80", weight=700) + text(540, 723, 350, "192.03", 65, weight=700)
    b += text(128, 814, 350, "ms · 中位", 27, color=MUTED) + text(540, 814, 350, "ms · P95", 27, color=MUTED)
    b += text(128, 867, 774, "20 个认证请求 / 4 线程 / 连接池预热，全部成功。", 27, color=MUTED)
    b += text(1018, 662, 774, "独立恢复与交付纪律", 34, weight=700)
    b += text(1018, 724, 774, "pg_dump → 独立临时数据库", 31, color="#188c80", weight=700)
    b += text(1018, 783, 774, "189,608 行、首尾日期与 SST 总和一致。", 29, color=MUTED)
    b += text(1018, 841, 774, "功能分支、PR 与 CI；.env 和本地数据不入 Git。", 29, color=MUTED)
    b += footer("依据：verification.md；browser-verification.json；backup-restore.json（均为历史发布验收）")
    slide(9, b, notes="来源docs/verification.md、docs/evidence/browser-verification.json、docs/evidence/backup-restore.json。2026-10-26发布验收95后端16前端，Ruff/TypeScript/build/migration通过。20认证请求4线程连接池预热全部成功，median88.76msP95192.03ms。pg_dump恢复独立临时DB核对行数189608、日期、SST sum。后续新增测试不得累加冒充新一次全量执行。")

    # === 10 / DELIVERY, TECHNICAL LESSONS AND BOUNDARIES ===
    b = header(10, "已完成一套能运行、解释与复查的课程应用", "将公开资料组织成可检索、可分析、可追溯的本地应用。", True)
    for x, n, title, detail in [(100, "01", "业务粒度", "落实为数据库键"), (690, "02", "查询权限", "落实为数据库角色"), (1280, "03", "分析结论", "对应来源与运行记录")]:
        b += line(x, 340, 540, 2, "#416370") + text(x, 366, 100, n, 30, color=MINT, weight=700)
        b += text(x, 424, 540, title, 45, weight=700) + text(x, 502, 540, detail, 33, color="#b9d2d8")
    b += text(100, 616, 1720, "已交付", 29, color=MINT, weight=700)
    b += text(100, 671, 1720, "本地应用 · 迁移与 SQL · 真实资料导入 · 安全智能问数 · 分析运行记录 · 验证证据 · 课程报告", 30, color="#e0edf0")
    b += line(100, 753, 1720, 1, "#355866")
    b += text(100, 789, 810, "当前边界", 31, weight=700)
    b += text(100, 845, 810, "历史资料；单机单 API 进程；示范预测仅验证\n一个格心；教学海域分区不构成正式地理边界。", 29, color="#afc9d1", h=112)
    b += text(1010, 789, 810, "后续方向 · 尚未实现", 31, weight=700)
    b += text(1010, 845, 810, "定期增量更新、独立任务队列，\n以及更多格心的外部验证。", 29, color="#afc9d1", h=112)
    b += footer("依据：README.md；traceability.md；verification.md。实现与边界均可追溯到本地项目资料。", True)
    slide(10, b, dark=True, notes="来源README.md、docs/traceability.md、docs/verification.md。已交付与未来方向分开。当前真实能力局限于历史资料、本地单API单进程、单格心预测示范；教学海域边界不构成正式地理划界。未来增量更新、任务队列、外部验证尚未实现。")


CSS = """
/* === DESIGN TOKENS: SELECTED OCEAN WORKBENCH === */
:root{--stage-bg:#051c28;--slide-bg:#fafcfb;--ink:#123441;--mint:#45d5be;--navy:#082f40}
*{box-sizing:border-box}body{font-family:'Noto Sans SC';-webkit-font-smoothing:antialiased}
.slide{font-family:'Noto Sans SC';color:var(--ink);overflow:visible;background:#fafcfb}
.slide.dark{color:#f1f8fa;background:#082f40}.txt{position:absolute;margin:0;line-height:1.5;white-space:pre-line;overflow:visible;z-index:2}
.shape,.picture{position:absolute}.shape{z-index:0}.picture{object-fit:contain;z-index:1}.tracked{letter-spacing:3px}.code{font-variant-numeric:tabular-nums}
.cover-art{position:absolute;right:26px;top:143px;width:840px;height:614px;opacity:.65}
/* === RESTRAINED OPACITY MOTION ONLY === */
.reveal{opacity:0;transition:opacity .38s ease}.slide.visible .reveal{opacity:1}
@media(prefers-reduced-motion:reduce){.reveal{transition:none;opacity:1}}
/* === CONTROLS OUTSIDE THE CONVERSION STAGE === */
.deck-controls{display:flex;gap:10px;align-items:center;bottom:12px;padding:7px 10px;background:#082f40;color:#d8e8eb;border:1px solid #42616d;font:14px 'Noto Sans SC';opacity:0;transition:opacity .15s}
.deck-controls:hover,.deck-controls:focus-within{opacity:1}.deck-controls button,.edit-toggle{border:1px solid #6d909c;background:#123e50;color:#eaf6f6;font:14px 'Noto Sans SC';padding:5px 10px;cursor:pointer}.deck-controls button:focus-visible,.edit-toggle:focus-visible{outline:2px solid #45d5be;outline-offset:3px}
.edit-hotzone{position:fixed;left:0;top:0;width:82px;height:82px;z-index:9998}.edit-toggle{position:fixed;left:14px;top:14px;z-index:9999;opacity:0;pointer-events:none}.edit-toggle.show,.edit-toggle.active{opacity:1;pointer-events:auto}
body.editing [data-edit-id]{outline:1px dashed #21a790;cursor:text}body.editing .txt:focus{outline:2px solid #21a790;background:#d9f7ed;color:#082f40}
@media print{.edit-hotzone,.edit-toggle{display:none}.reveal{opacity:1!important}}
"""

JS = """
/* === FIXED-STAGE NAVIGATION === */
class SlidePresentation {
 constructor(){this.slides=[...document.querySelectorAll('.slide')];this.currentSlide=0;this.stage=document.getElementById('deckStage');this.editing=false;this.storageKey='ocean-sentinel-course-deck-v1';this.restore();this.fit();window.addEventListener('resize',()=>this.fit());this.setup();this.showSlide(0)}
 fit(){const k=Math.min(innerWidth/1920,innerHeight/1080);this.stage.style.transform=`translate(${(innerWidth-1920*k)/2}px,${(innerHeight-1080*k)/2}px) scale(${k})`}
 showSlide(index){this.currentSlide=Math.max(0,Math.min(Number(index)||0,this.slides.length-1));this.slides.forEach((s,i)=>{s.classList.toggle('active',i===this.currentSlide);s.classList.toggle('visible',i===this.currentSlide)});document.getElementById('pageCount').textContent=`${this.currentSlide+1} / ${this.slides.length}`;return this.currentSlide}
 toggleEdit(){this.editing=!this.editing;document.body.classList.toggle('editing',this.editing);document.querySelectorAll('[data-edit-id]').forEach(e=>e.contentEditable=String(this.editing));document.getElementById('editToggle').classList.toggle('active',this.editing);document.getElementById('editToggle').textContent=this.editing?'完成编辑 (E)':'编辑 (E)'}
 restore(){try{const data=JSON.parse(localStorage.getItem(this.storageKey)||'{}');document.querySelectorAll('[data-edit-id]').forEach(e=>{if(Object.prototype.hasOwnProperty.call(data,e.dataset.editId))e.textContent=data[e.dataset.editId]})}catch(e){console.info('本地编辑记录不可用',e.message)}}
 save(){const data={};document.querySelectorAll('[data-edit-id]').forEach(e=>data[e.dataset.editId]=e.textContent);try{localStorage.setItem(this.storageKey,JSON.stringify(data))}catch(e){console.info('本地保存不可用',e.message)}}
 export(){this.save();const copy=document.documentElement.cloneNode(true);copy.querySelector('body').classList.remove('editing');copy.querySelectorAll('[data-edit-id]').forEach(e=>e.removeAttribute('contenteditable'));copy.querySelectorAll('.slide').forEach((s,i)=>{s.classList.toggle('active',i===0);s.classList.toggle('visible',i===0)});copy.querySelector('#editToggle').classList.remove('active','show');copy.querySelector('#editToggle').textContent='编辑 (E)';copy.querySelector('#pageCount').textContent='1 / 10';const blob=new Blob(['<!doctype html>\\n'+copy.outerHTML],{type:'text/html;charset=utf-8'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='海温智测-应用系统开发.html';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
 setup(){document.getElementById('previous').onclick=()=>this.showSlide(this.currentSlide-1);document.getElementById('next').onclick=()=>this.showSlide(this.currentSlide+1);document.getElementById('editToggle').onclick=()=>this.toggleEdit();document.getElementById('saveFile').onclick=()=>this.export();
 document.addEventListener('input',e=>{if(e.target.hasAttribute('data-edit-id'))this.save()});
 document.addEventListener('keydown',e=>{const typing=e.target.isContentEditable;if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();this.export();return}if(e.key==='Escape'&&this.editing){this.toggleEdit();return}if(typing)return;if(e.key.toLowerCase()==='e'){e.preventDefault();this.toggleEdit();return}if(['ArrowRight','ArrowDown','PageDown',' '].includes(e.key)){e.preventDefault();this.showSlide(this.currentSlide+1)}if(['ArrowLeft','ArrowUp','PageUp'].includes(e.key)){e.preventDefault();this.showSlide(this.currentSlide-1)}if(e.key==='Home')this.showSlide(0);if(e.key==='End')this.showSlide(this.slides.length-1)});
 let wheelAt=0;window.addEventListener('wheel',e=>{if(this.editing||Math.abs(e.deltaY)<20)return;e.preventDefault();if(Date.now()-wheelAt>420){this.showSlide(this.currentSlide+(e.deltaY>0?1:-1));wheelAt=Date.now()}},{passive:false});
 let touchX=0,touchY=0;window.addEventListener('touchstart',e=>{touchX=e.changedTouches[0].clientX;touchY=e.changedTouches[0].clientY},{passive:true});window.addEventListener('touchend',e=>{if(this.editing)return;const dx=e.changedTouches[0].clientX-touchX,dy=e.changedTouches[0].clientY-touchY;if(Math.max(Math.abs(dx),Math.abs(dy))>45)this.showSlide(this.currentSlide+((Math.abs(dx)>Math.abs(dy)?dx:dy)<0?1:-1))},{passive:true});
 const hot=document.querySelector('.edit-hotzone'),toggle=document.getElementById('editToggle');let hide;const show=()=>{clearTimeout(hide);toggle.classList.add('show')};const delayHide=()=>{hide=setTimeout(()=>{if(!this.editing)toggle.classList.remove('show')},400)};hot.onmouseenter=show;hot.onmouseleave=delayHide;toggle.onmouseenter=show;toggle.onmouseleave=delayHide;hot.onclick=()=>this.toggleEdit();}
}
window.deck=new SlidePresentation();
"""


def font_face(weight: int, chars: str) -> str:
    path = FONT_DIR / f"NotoSansSC-w{weight}.ttf"
    if not path.exists():
        raise FileNotFoundError(f"Build font missing: {path}. Install/cache Noto Sans SC regular and bold first.")
    font = TTFont(path)
    options = subset.Options()
    options.flavor = "woff2"
    sub = subset.Subsetter(options=options)
    sub.populate(text=chars)
    sub.subset(font)
    font.flavor = "woff2"
    out = BytesIO()
    font.save(out)
    encoded = base64.b64encode(out.getvalue()).decode("ascii")
    return f"@font-face{{font-family:'Noto Sans SC';font-style:normal;font-weight:{weight};font-display:block;src:url(data:font/woff2;base64,{encoded}) format('woff2')}}"


def build() -> None:
    make_slides()
    body = "\n".join(SLIDES)
    controls = '<div class="edit-hotzone" aria-hidden="true"></div><button class="edit-toggle" id="editToggle" title="按 E 切换编辑模式">编辑 (E)</button><nav class="deck-controls" aria-label="演示导航"><button id="previous" aria-label="上一页">←</button><span id="pageCount" aria-live="polite">1 / 10</span><button id="next" aria-label="下一页">→</button><button id="saveFile" title="Ctrl+S 导出已编辑的自包含 HTML">保存文件</button></nav>'
    chars = html.unescape(re.sub(r"<[^>]+>", "", body + controls)) + "编辑完成保存文件0123456789 / (E)→←"
    fonts = font_face(400, chars) + font_face(700, chars)
    base = (SKILL / "viewport-base.css").read_text(encoding="utf-8")
    result = f'<!doctype html>\n<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>海温智测 · 应用系统开发</title><meta name="description" content="基于真实海温资料、PostgreSQL与安全AI-SQL的课程应用系统开发。10页可编辑离线演示，历史验收日期2026-10-26。"><!-- Font: Noto Sans SC, Google Fonts, SIL Open Font License 1.1. Source https://github.com/google/fonts/tree/main/ofl/notosanssc ; license https://openfontlicense.org/ --><style>/* === EMBEDDED GOOGLE FONT === */{fonts}\n{base}\n{CSS}</style></head><body><div class="deck-viewport"><main class="deck-stage" id="deckStage">{body}</main></div>{controls}<script>{JS}</script></body></html>'
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(result, encoding="utf-8")
    print(f"Built {OUTPUT} ({OUTPUT.stat().st_size:,} bytes; {len(SLIDES)} slides)")


async def qa() -> None:
    from playwright.async_api import async_playwright

    target = ROOT / ".local" / "presentation" / "html"
    target.mkdir(parents=True, exist_ok=True)
    result: dict[str, object] = {"errors": [], "external_requests": [], "slides": []}
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="msedge", headless=True)
        page = await browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        page.on("pageerror", lambda e: result["errors"].append(str(e)))
        page.on("request", lambda r: result["external_requests"].append(r.url) if r.url.startswith(("http:", "https:")) else None)
        await page.goto(OUTPUT.as_uri())
        await page.evaluate("document.fonts.ready")
        for i in range(10):
            await page.evaluate("i=>window.deck.showSlide(i)", i)
            await page.wait_for_timeout(440)
            await page.screenshot(path=str(target / f"slide-{i+1:02d}.png"))
            check = await page.evaluate("""() => {const s=document.querySelector('.slide.active');const ts=[...s.querySelectorAll('[data-edit-id]')];return {page:window.deck.currentSlide+1, textOutsideStage:ts.flatMap(e=>{const r=document.createRange();r.selectNodeContents(e);return [...r.getClientRects()].filter(b=>b.width&&b.height&&(b.left<0||b.top<0||b.right>1921||b.bottom>1081)).map(()=>e.dataset.editId)}), textBoxOverflow:ts.filter(e=>{const r=document.createRange();r.selectNodeContents(e);return r.getBoundingClientRect().right>e.getBoundingClientRect().right+2}).map(e=>({id:e.dataset.editId,text:e.textContent})), fonts:document.fonts.status}}""")
            result["slides"].append(check)
        await page.set_viewport_size({"width": 390, "height": 844})
        await page.evaluate("window.deck.showSlide(3)")
        await page.screenshot(path=str(target / "phone.png"))
        result["phone"] = await page.evaluate("({viewport:[innerWidth,innerHeight],scroll:[document.documentElement.scrollWidth,document.documentElement.scrollHeight],stage:[document.querySelector('.deck-stage').getBoundingClientRect().width,document.querySelector('.deck-stage').getBoundingClientRect().height]})")
        await page.keyboard.press("ArrowRight")
        result["keyboard_navigation"] = await page.evaluate("window.deck.currentSlide===4")
        await page.keyboard.press("e")
        result["inline_edit"] = await page.evaluate("document.querySelector('[data-edit-id]').isContentEditable")
        await page.keyboard.press("Escape")
        await browser.close()
    (target / "qa.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qa", action="store_true", help="Render all slides and inspect bounds with headless Edge")
    args = parser.parse_args()
    build()
    if args.qa:
        asyncio.run(qa())
