"""Author the latest ten-page deck; reuse the original deck's rendering helpers.

The original presentation is preserved. Screenshots are genuine 2026-11-08
browser captures; scientific/model evidence retains its own 2026-10-26 date.
Run: python scripts/build_presentation_latest.py
"""
from __future__ import annotations

import base64
import html
import re
from io import BytesIO

from fontTools import subset
from fontTools.ttLib import TTFont
from lxml import html as parser

import build_presentation as base

ROOT = base.ROOT
OUTPUT = ROOT / "docs/presentation/海温智测-最新版系统开发.html"
text, box, line, image, bullet = base.text, base.box, base.line, base.image, base.bullet
NAVY, MINT, INK, MUTED, BORDER = base.NAVY, base.MINT, base.INK, base.MUTED, base.BORDER
old_make_slides = base.make_slides


def header(number: int, title: str, lead: str, dark: bool = False) -> str:
    muted = "#abc7cf" if dark else MUTED
    return (text(100, 48, 1450, f"OCEAN SENTINEL  /  最新版系统开发  /  {number:02d}", 24, color=muted)
            + line(100, 96, 1720, 1, "#355866" if dark else BORDER)
            + text(100, 122, 1720, title, 60, weight=700)
            + text(100, 220, 1720, lead, 32, color=muted))


def footer(source: str, dark: bool = False) -> str:
    return line(100, 980, 1720, 1, "#355866" if dark else BORDER) + text(100, 1000, 1720, source, 22, color="#a8c4cc" if dark else MUTED)


def replacement(number: int, body: str, notes: str) -> str:
    base.slide(number, body, notes=notes)
    return base.SLIDES.pop()


def product() -> str:
    b = header(2, "七个页面，连接查看、分析与管理", "用户任务决定页面组织，角色权限限定可执行的操作。")
    b += image("docs/media/latest/dashboard.png", (0, 0, 1440, 1144), 100, 300, 840, 667,
               "2026年11月8日新版海域总览，含导航、历史资料日期、指标与完整海温空间分布")
    b += bullet(1010, 310, 810, "查看者：找到资料、理解变化", "海域总览 → 观测筛选 → 单点时序与 CSV。资料日期与来源始终可见。", h=115)
    b += bullet(1010, 500, 810, "分析者：提出问题、保存依据", "异常确认、统计预测、自然语言或安全 SQL；每次分析关联运行或查询记录。", h=115)
    b += bullet(1010, 690, 810, "管理员：维护资料与访问边界", "维护用户、格心、规则与导入；后端统一校验权限，管理操作进入审计。", h=115)
    b += text(1035, 897, 785, "新版：手机导航、明确筛选、键盘操作与状态反馈。", 27, color="#188c80")
    b += footer("新版真实界面：2026-11-08；资料截止：2025-12-31。依据：api-contract.md；ui-refinement.json。")
    return replacement(2, b, "七页为海域总览、观测数据、异常监测、海温预测、智能问数、数据管理、系统管理。截图是2026-11-08真实浏览器采集，资料仍为历史数据。查看者、分析者、管理员权限由后端校验。新版增加手机导航焦点约束与Escape关闭、筛选与CSV范围提示、加载/错误/空状态。来源docs/api-contract.md、docs/evidence/ui-refinement.json、docs/media/latest/dashboard.png。")


def relation_model() -> str:
    b = header(4, "十二张表，分开保存事实与分析运行", "按规范化原则拆分字典、观测与运行元信息；派生结果保留受控冗余。")
    # Editable orthogonal connections. Labels express maximum cardinality.
    for x, y, w, h in [(244, 330, 716, 2), (244, 330, 2, 26), (958, 330, 2, 26),
                        (388, 420, 70, 2), (746, 420, 70, 2), (1104, 420, 70, 2), (1462, 420, 70, 2),
                        (958, 484, 2, 72), (602, 554, 358, 2), (602, 554, 2, 56),
                        (1318, 484, 2, 126), (388, 674, 70, 2), (1462, 674, 70, 2),
                        (388, 864, 70, 2), (244, 778, 716, 2), (244, 778, 2, 36), (960, 778, 2, 36)]:
        b += line(x, y, w, h, "#91ada8")
    b += text(488, 287, 440, "来源外键 · 1:N", 24, color="#188c80", align="center")
    for x, y, value in [(392, 377, "1—N"), (750, 377, "1—N"), (1108, 377, "N—1"), (1466, 377, "N—1"),
                         (392, 631, "1—N"), (1466, 631, "1—N"), (392, 821, "1—N"),
                         (800, 516, "1—N"), (1335, 528, "1—N"), (625, 738, "1—N")]:
        b += text(x, y, 65, value, 22, color="#188c80", align="center")
    entities = [
        (100, 356, "data_sources", "id PK · 产品 / 来源 URL"),
        (458, 356, "import_runs", "id PK · source_id FK"),
        (816, 356, "observations", "point / source / run FK"),
        (1174, 356, "monitoring_points", "id PK · area_id FK"),
        (1532, 356, "sea_areas", "id PK · code 唯一"),
        (100, 610, "alert_rules", "id PK · 指标 / 阈值"),
        (458, 610, "alerts", "id PK · rule/point/obs FK"),
        (1174, 610, "forecast_runs", "id PK · point_id FK"),
        (1532, 610, "forecasts", "id PK · run_id FK"),
        (100, 814, "users", "id PK · username 唯一"),
        (458, 814, "query_logs", "id PK · user_id FK"),
        (816, 814, "audit_logs", "id PK · user_id FK"),
    ]
    for x, y, name, detail in entities:
        h = 112 if y == 814 else 128
        b += box(x, y, 288, h, "#f1f6f4", BORDER) + box(x, y, 5, h, "#188c80")
        b += text(x + 16, y + 17, 257, name, 26, weight=700)
        b += text(x + 16, y + 69, 257, detail, 21, color=MUTED)
    b += text(1174, 809, 646, "观测业务键：格心 × 资料日 × 来源", 28, weight=700)
    b += text(1174, 866, 646, "预测格心 / 目标日冗余由触发器校验。", 26, color=MUTED)
    b += text(100, 939, 1720, "关系线表示最大基数；部分外键可空，父记录可以尚无子记录。省略辅助用户外键及部分格心关联。", 22, color=MUTED)
    b += footer("依据：database-design.md；models.py；Alembic 迁移。观测、预警和预测均有独立业务组合唯一键。")
    return replacement(4, b, "全部12表。每条画出的边对应真实外键。特别observations.import_run_id和alerts.observation_id均可空，故标注最大基数而非强制存在性。data_sources直接关联observations，也经import_runs留存来源批次。省略monitoring_points→alerts/forecasts以及用户创建规则、确认预警的辅助外键。观测UNIQUE(point_id, observed_on, source_id)，预警UNIQUE(rule_id, point_id, observed_on)，预测UNIQUE(run_id, target_date)和UNIQUE(run_id, horizon)。自增主键不能替代业务唯一键。不宣称全部表严格3NF：forecasts.point_id/target_date是受控冗余，预警保存规则快照。现有两个触发器保护历史坐标及预测跨表一致性。来源docs/database-design.md、backend/app/models.py和迁移。")


def analysis() -> str:
    b = header(6, "分析有依据，任务状态如实呈现", "按时间验证模型，并让用户分清历史资料、分析运行与预测目标日。")
    b += image("docs/media/latest/forecast.png", (304, 848, 1064, 1460), 100, 318, 790, 636,
               "2026年11月8日新版预测图局部，显示历史运行3的完整时序图与2026年1月1至3日预测结果")
    b += text(970, 307, 850, "按时间分离，避免未来信息泄漏", 34, weight=700)
    # 820 px of data marks: widths are exactly 60/20/20, excluding two 15 px gaps.
    for x, w, label, detail in [(970, 492, "60% 训练", "拟合模型"), (1477, 164, "20% 验证", "选模 / 校准"), (1656, 164, "20% 测试", "最终评估")]:
        b += box(x, 378, w, 108, "#e8f3ef", BORDER) + text(x+14, 390, w-28, label, 28, color="#188c80", weight=700)
        b += text(x+14, 438, w-28, detail, 24, color=MUTED)
    b += text(970, 519, 850, "三步长平均测试 MAE / °C", 27, color=MUTED)
    b += text(970, 558, 370, "0.3080", 64, color="#188c80", weight=700) + text(1420, 558, 400, "0.3513", 64, weight=700)
    b += text(970, 651, 370, "选定模型", 27, color=MUTED) + text(1420, 651, 400, "持续性基线", 27, color=MUTED)
    b += line(970, 714, 850, 1)
    b += text(970, 745, 850, "新版状态反馈", 32, weight=700)
    b += text(970, 801, 850, "请求中 / 排队 / 运行 / 失败分别呈现；\n选中失败运行时，不显示旧运行指标。", 30, color=MUTED)
    b += text(970, 906, 850, "异常预警依阈值触发，与长期海洋热浪识别有别。", 26, color="#188c80")
    b += footer("界面：11-08；回测：10-26，29.125°N / 123.125°E 单格心。目标日：2026-01-01—03；science.json。")
    return replacement(6, b, "截图于2026-11-08采集，显示2026-10-26保存的历史运行，未重新训练。资料截止2025-12-31，统计外推目标日2026-01-01至03。示范格心29.125N123.125E，按时间60/20/20分割，验证集选模型与校准区间，测试集最终评估。三步长MAE等权均值模型0.308043°C、持续性基线0.35125°C。仅此单格心历史回测，不能推广为全海域预报能力。最新版前端区分提交中、pending/running、completed/failed/unknown，只有完成运行展示结果；选中失败运行时不显示旧运行指标。网络请求错误时可保留先前选择的历史运行。预警默认以提供方距平阈值触发，不构成长气候态海洋热浪检测。来源docs/evidence/science.json、docs/evidence/ui-refinement.json、frontend/src/pages/Forecasts.tsx、docs/media/latest/forecast.png。")


def ai_security() -> str:
    b = header(7, "自然语言与手动 SQL，共用查询防线", "模型生成候选 SQL；可访问的视图、执行权限与资源上限由系统控制。")
    names = ["用户问题", "DeepSeek", "AST 校验", "视图白名单", "只读事务", "结果与审计"]
    details = ["明确分析意图", "生成候选 SQL", "语句 / 作用域", "5 个科学视图", "ocean_reader", "行数 / 截断"]
    for i, (name, detail) in enumerate(zip(names, details, strict=True)):
        x = 100 + i*291
        b += box(x, 309, 264, 122, "#eaf3f0", BORDER) + text(x+14, 328, 236, name, 31, weight=700, align="center")
        b += text(x+14, 381, 236, detail, 24, color=MUTED, align="center")
        if i < 5:
            b += text(x+264, 345, 27, "→", 23, color="#188c80", align="center")
    b += text(100, 484, 860, "执行边界落实到数据库", 34, weight=700)
    b += text(100, 548, 860, "拒绝写入、系统目录和越界表引用；\n独立角色仅获科学视图 SELECT 权限。", 30, color=MUTED)
    b += text(100, 681, 300, "5 秒", 60, color="#188c80", weight=700) + text(520, 681, 440, "500 行", 60, weight=700)
    b += text(100, 769, 300, "语句超时", 27, color=MUTED) + text(520, 769, 440, "结果上限 · 明确截断", 27, color=MUTED)
    b += text(100, 850, 860, "历史自然语言联调：10-26 已记录成功。\n本次截图：11-08 手动安全 SQL 实际返回。", 28, color=MUTED)
    b += text(1040, 448, 780, "实查 v_observations：189,608 行", 28, color="#188c80", weight=700)
    b += image("docs/media/latest/query-result.png", (304, 986, 1080, 1434), 1040, 492, 780, 450,
               "2026年11月8日真实手动安全SQL，查询v_observations返回189608条观测记录；此图不是自然语言模型调用")
    b += footer("依据：query-security.json；campus-api-direct.json（10-26 模型联调）；ui-refinement.json（11-08 手动 SQL）。")
    return replacement(7, b, "SQL生成阶段仅提供五个安全视图的结构与资料末日；结果解释阶段提供问题、SQL、列名与最多30行受限科学查询结果，不发送凭据或用户表。五个视图为：v_observations、v_latest_observations、v_alerts、v_forecasts、v_area_daily。自然语言生成候选SQL，手动SQL从同一AST防线进入；不向模型发送凭据或用户表。AST校验语句、函数、引用和嵌套作用域，ocean_reader独立只读角色与只读事务提供第二层保护，statement_timeout为5秒、结果上限500行。历史独立角色探针：访问users被42501拒绝，写入被25006拒绝。2026-11-08截图为manual安全SQL：SELECT COUNT(*) AS total_count FROM v_observations，返回189608，未调用外部模型。2026-10-26校园DeepSeek-V4.1-Flash真实自然语言联调另见campus-api-direct.json。来源docs/evidence/query-security.json、docs/evidence/campus-api-direct.json、docs/evidence/ui-refinement.json。")


def verification() -> str:
    b = header(9, "每次迭代，都留下可复查的证据", "最新界面验证与历史科学、数据库验收分别记录，覆盖范围清楚可查。")
    b += text(100, 307, 1270, "2026.11.08  /  前端与真实浏览器", 31, color="#188c80", weight=700)
    b += line(100, 367, 1270, 2, "#188c80")
    b += text(100, 390, 220, "26", 84, color="#188c80", weight=700) + text(350, 403, 1020, "项前端测试通过", 36, weight=700)
    b += text(350, 463, 1020, "合成 HTTP 夹具；TypeScript 检查与生产构建通过。", 28, color=MUTED)
    b += text(100, 550, 220, "7", 84, color="#188c80", weight=700) + text(350, 565, 1020, "页桌面 / 手机界面检查", 36, weight=700)
    b += text(350, 626, 1020, "1440px 与 390px：页面无横溢、脚本无报错。\n导航焦点与 Escape 关闭验证通过。", 28, color=MUTED)
    b += line(100, 744, 1270, 1)
    b += text(100, 777, 1270, "2026.10.26  /  保留的历史验收证据", 31, weight=700)
    b += text(100, 840, 1270, "95 项后端测试；索引与认证接口实验；\npg_dump 独立恢复后，行数、日期与 SST 总和一致。", 30, color=MUTED)
    b += image("docs/media/latest/observations-mobile.png", (0, 0, 390, 880), 1479, 320, 264, 596,
               "2026年11月8日390像素手机观测页，含日期筛选、CSV范围说明及表格横向滑动提示")
    b += text(1405, 938, 415, "手机观测页 · 真实局部", 22, color=MUTED, align="center")
    b += footer("依据：ui-refinement.json；verification.md；backup-restore.json。新版验证不等同于重新执行全栈验收。")
    return replacement(9, b, "最新界面来源commit7ff809d，2026-11-08验收26项前端测试（原16+新增10），测试使用合成HTTP夹具；TypeScript检查与生产构建通过。真实Edge浏览器在1440×1000与390×844检查7页，页面级横向溢出0、脚本错误0；另验证手机导航焦点约束、Escape关闭与焦点恢复、登录主操作首屏可见、品牌404。真实手动安全SQL返回189608，但本次没有调用外部模型，也没有重跑全部数据库与科学流程。95项后端测试、20认证请求/4线程实验、索引实验、独立pg_dump恢复均引用2026-10-26记录。恢复核对189608行、首尾日期与SST总和5014662.7687。来源docs/evidence/ui-refinement.json、docs/verification.md、docs/evidence/backup-restore.json。")


def make_latest() -> None:
    old_make_slides()
    original = list(base.SLIDES)
    base.SLIDES.clear()
    latest = {2: product(), 4: relation_model(), 6: analysis(), 7: ai_security(), 9: verification()}
    for number, content in enumerate(original, 1):
        if number == 1:
            content = content.replace("数据库系统原理课程设计 · 应用系统开发", "数据库系统原理课程设计 · 最新系统 · 2026.11.08")
        elif number == 3:
            content = content.replace("分层实现，由本地 PostgreSQL 保存业务事实", "分层实现，由 PostgreSQL 保存业务事实")
        elif number == 5:
            content = content.replace("每次导入有来源，每条事实有完整性约束", "每次导入有来源，每条事实有约束")
        elif number == 8:
            content = content.replace("索引顺序由查询条件决定，用执行计划验证", "索引顺序由查询条件决定")
        elif number == 10:
            content = content.replace("已完成一套能运行、解释与复查的课程应用", "可运行、可解释，也能回到证据")
            content = content.replace("本地应用 · 迁移与 SQL · 真实资料导入 · 安全智能问数 · 分析运行记录 · 验证证据 · 课程报告", "最新版应用 · 迁移与 SQL · 真实资料导入 · 安全问数 · 分析运行 · 验证证据 · 课程报告 · HTML / PPT")
        base.SLIDES.append(latest.get(number, content))


def font_face(weight: int, chars: str) -> str:
    """Deterministic embedded subset: preserve source font timestamps."""
    font = TTFont(base.FONT_DIR / f"NotoSansSC-w{weight}.ttf", recalcTimestamp=False)
    options = subset.Options()
    options.flavor = "woff2"
    sub = subset.Subsetter(options=options)
    sub.populate(text=chars)
    sub.subset(font)
    font.flavor = "woff2"
    stream = BytesIO()
    font.save(stream)
    encoded = base64.b64encode(stream.getvalue()).decode("ascii")
    return f"@font-face{{font-family:'Noto Sans SC';font-style:normal;font-weight:{weight};font-display:block;src:url(data:font/woff2;base64,{encoded}) format('woff2')}}"


def write_content() -> None:
    """Keep a reviewable text/evidence companion in sync with the rendered deck."""
    chunks = ["# 海温智测：最新版系统开发演示稿\n\n10页，供教师独立阅读。编制日期：2026-11-08。应用界面基线：7ff809d。\n\n界面截图与26项前端测试来自2026-11-08；资料规模、模型回测、数据库安全/性能与恢复实验保留2026-10-26的记录日期。11月8日手动SQL再次验证总行数，没有重新调用模型。"]
    for i, content in enumerate(base.SLIDES, 1):
        node = parser.fromstring(content)
        texts = [p.text_content() for p in node.xpath('.//*[@data-edit-id]')]
        title = "海温智测" if i == 1 else texts[1]
        notes = node.xpath('.//aside')[0].text_content()
        chunks.append(f"## {i:02d}｜{title}\n\n" + "\n\n".join(texts[2:] if i != 1 else texts) + "\n\n讲解与证据：\n\n" + notes)
    (OUTPUT.parent / "最新版内容与证据.md").write_text("\n\n".join(chunks) + "\n", encoding="utf-8")


if __name__ == "__main__":
    base.OUTPUT = OUTPUT
    base.header = header
    base.font_face = font_face
    base.make_slides = make_latest
    base.JS = base.JS.replace("ocean-sentinel-course-deck-v1", "ocean-sentinel-latest-deck-v2").replace("海温智测-应用系统开发.html", OUTPUT.name)
    base.build()
    source = OUTPUT.read_text(encoding="utf-8")
    source = source.replace("<title>海温智测 · 应用系统开发</title>", "<title>海温智测 · 最新版系统开发</title>")
    source = source.replace("10页可编辑离线演示，历史验收日期2026-10-26。", "10页可编辑离线演示。2026-11-08新版界面与前端验证；科学与数据库实验引用2026-10-26记录。")
    OUTPUT.write_text(source, encoding="utf-8")
    write_content()
