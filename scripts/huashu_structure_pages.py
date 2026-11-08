"""Editable architecture, relational structure, and import plates for the atlas deck.

Only this module owns these three pages. The caller supplies its drawing helpers
so text IDs remain unique across the complete deck. No assets or services load.
"""
from __future__ import annotations

from typing import Any


def build_structure_pages(d: Any) -> list[dict[str, str]]:
    """Return slides 3--5 as title/body/note/bg dictionaries, in deck order."""
    ink, blue, teal = "#142c47", "#235be7", "#066c77"
    muted, rule, light = "#52677b", "#cbd8e4", "#eff5fa"
    white, pale, warm = "#ffffff", "#bdd0e3", "#d66235"
    logos = d.LOGOS
    pages: list[dict[str, str]] = []

    # Architecture: the application mediates both external providers, while the
    # database is visually the largest destination and the authoritative store.
    b = d.r(0, 0, 1920, 1080, ink) + d.mark(True)
    b += d.t(88, 142, 1190, "应用负责处理，\n数据库保存事实。", 80, white, 700, 1.25)
    b += d.t(1380, 154, 452, "本地运行\n模块化单体架构", 30, pale, 400, 1.7)

    # Connectors are drawn before their nodes, so boxes mask their endpoints.
    b += d.r(468, 522, 152, 3, "#80a4c9")
    b += d.t(546, 477, 70, "→", 40, "#b5d5f2", 400, 1)
    b += d.t(481, 552, 133, "HTTP API", 22, pale)
    b += d.r(1200, 522, 155, 3, "#80a4c9")
    b += d.t(1277, 477, 70, "→", 40, "#b5d5f2", 400, 1)
    b += d.t(1214, 560, 133, "事务写入\n受控读取", 23, pale, 400, 1.65)
    b += d.r(468, 820, 79, 3, "#80a4c9")
    b += d.r(544, 654, 3, 169, "#80a4c9")
    b += d.r(544, 654, 76, 3, "#80a4c9")
    b += d.t(555, 609, 62, "→", 38, "#b5d5f2", 400, 1)
    b += d.r(908, 705, 3, 85, "#80a4c9")
    b += d.t(868, 725, 70, "↑", 36, "#b5d5f2", 400, 1)
    b += d.t(949, 732, 260, "生成SQL与结果解释", 24, pale)

    b += d.r(88, 430, 380, 210, "#233d59")
    b += d.t(115, 456, 326, "React", 48, white, 700)
    b += d.r(378, 451, 68, 68, white)
    b += d.pic(logos / "react.svg", 385, 458, 54, 54)
    b += d.t(115, 536, 326, "TypeScript浏览器界面\n查看、分析与管理", 30, pale, 400, 1.5)

    b += d.r(620, 365, 580, 340, blue)
    b += d.r(657, 393, 384, 97, white)
    b += d.pic(logos / "fastapi.png", 669, 397, 360, 89)
    b += d.t(660, 495, 502, "业务与科学分析服务", 35, white, 700)
    b += d.t(660, 561, 502, "身份与角色校验\n导入事务、预测与安全SQL守卫", 30, "#e6efff", 400, 1.7)

    b += d.r(1355, 330, 477, 605, "#edf4fb")
    b += d.t(1392, 358, 407, "PostgreSQL", 48, ink, 700)
    b += d.pic(logos / "postgresql.svg", 1739, 352, 61, 64)
    b += d.t(1394, 430, 400, "系统权威存储", 29, muted)
    b += d.t(1388, 494, 153, "12", 82, blue, 700, 1.15)
    b += d.t(1546, 523, 247, "张业务表", 31, ink, 700)
    b += d.t(1391, 615, 150, "5", 82, blue, 700, 1.15)
    b += d.t(1546, 643, 247, "个安全视图", 31, ink, 700)
    b += d.t(1391, 735, 150, "2", 82, blue, 700, 1.15)
    b += d.t(1546, 763, 247, "个触发器", 31, ink, 700)
    b += d.t(1394, 854, 400, "历史坐标保护、预测一致性", 23, muted)

    b += d.r(88, 748, 380, 150, "#234c59")
    b += d.t(115, 769, 240, "NOAA OISST", 34, white, 700)
    b += d.pic(logos / "noaa.svg", 368, 765, 77, 77)
    b += d.t(115, 839, 326, "公开资料的获取与校验", 30, "#d3e9ee")
    b += d.t(90, 925, 455, "网格分析资料，非物理测站", 24, pale)
    b += d.r(620, 790, 580, 130, "#233d59", "#64809d")
    b += d.r(650, 805, 278, 57, white)
    b += d.pic(logos / "deepseek.svg", 662, 811, 254, 46)
    b += d.t(654, 869, 512, "自然语言问题 → 候选SQL", 30, pale)
    b += d.foot("依据：architecture.md、api-contract.md、database-design.md。数据库表、视图与触发器见Alembic迁移。", True)
    pages.append({
        "title": "应用负责处理，数据库保存事实",
        "body": b,
        "note": (
            "架构来源：docs/architecture.md、docs/api-contract.md、docs/database-design.md；"
            "实现：backend/app/models.py、backend/app/services/ai_query.py、backend/app/services/sql_guard.py及backend/alembic/。"
            "React/TypeScript、FastAPI与PostgreSQL构成本地模块化单体。NOAA提供真实OISST v2.1网格分析资料，"
            "DeepSeek生成候选SQL与受限结果解释；应用执行同一守卫后，使用仅获五个安全视图SELECT权限的读账号执行。"
            "普通业务写入由应用连接承担。十二张业务表、五个security_barrier安全视图与两个数据库触发器，"
            "分别对应关系存储、安全科学查询、历史坐标保护与预测冗余一致性。"
            "官方标识使用主模块d.LOGOS下的React、FastAPI、PostgreSQL、NOAA与DeepSeek原始资产；"
            "出处见shared/logos/asset-sources.md，保持原比例与原色。"
        ),
        "bg": ink,
    })

    # Relations: a highlighted factual core, two branches for derived science,
    # and an explicitly separate identity/audit strip. All labels are editable.
    b = d.mark()
    b += d.t(88, 133, 1744, "十二张表，围绕观测事实展开。", 78, ink, 700, 1.25)
    b += d.t(91, 244, 1735, "连线表示主要外键。1:N / N:1为最大基数，*表示该外键可空。", 26, muted)
    b += d.r(700, 328, 520, 292, "#e4edff")
    b += d.r(55, 678, 766, 155, "#edf6f4")
    b += d.r(1024, 678, 834, 155, "#eef3fb")
    b += d.r(55, 872, 1803, 116, "#f2f5f8")

    # Source -> run, source -> observation, run -> observation.
    b += d.r(224, 449, 2, 81, "#88a9bd")
    b += d.r(363, 395, 367, 2, "#88a9bd")
    b += d.r(363, 578, 183, 2, "#88a9bd")
    b += d.r(544, 534, 2, 46, "#88a9bd")
    b += d.r(544, 534, 186, 2, "#88a9bd")
    b += d.t(247, 474, 140, "1:N*", 23, teal)
    b += d.t(511, 356, 120, "1:N", 24, teal)
    b += d.t(570, 549, 130, "1:N*", 24, teal)

    # Area -> point -> observation, then point -> forecast run.
    b += d.r(1620, 440, 2, 70, "#88a9bd")
    b += d.r(1190, 563, 220, 2, "#88a9bd")
    b += d.t(1648, 461, 130, "1:N", 24, teal)
    b += d.t(1254, 524, 130, "N:1", 24, teal)
    b += d.r(1340, 563, 2, 83, "#88a9bd")
    b += d.r(1225, 644, 117, 2, "#88a9bd")
    b += d.r(1225, 644, 2, 60, "#88a9bd")
    b += d.t(1355, 626, 100, "1:N", 22, teal)

    # Observation -> alert, rule -> alert, run -> forecast.
    b += d.r(953, 585, 2, 63, "#88a9bd")
    b += d.r(628, 646, 327, 2, "#88a9bd")
    b += d.r(628, 646, 2, 58, "#88a9bd")
    b += d.t(820, 606, 130, "1:N*", 24, teal)
    b += d.r(388, 758, 82, 2, "#88a9bd")
    b += d.t(396, 718, 73, "1:N", 23, teal)
    b += d.r(1400, 758, 110, 2, "#88a9bd")
    b += d.t(1417, 718, 92, "1:N", 23, teal)

    # The user FK is nullable in both persistent logs.
    b += d.r(388, 931, 212, 2, "#9cb0bf")
    b += d.r(496, 855, 2, 78, "#9cb0bf")
    b += d.r(496, 855, 801, 2, "#9cb0bf")
    b += d.r(1295, 855, 2, 30, "#9cb0bf")
    b += d.t(425, 889, 170, "1:N*", 23, teal)
    b += d.t(958, 818, 130, "1:N*", 22, teal)

    def node(x: int, y: int, w: int, name: str, fields: str, *, h: int = 110, fill: str = white) -> str:
        return (
            d.r(x, y, w, h, fill, rule)
            + d.t(x + 18, y + 11, w - 36, name, 30, ink, 700, 1.3)
            + d.t(x + 18, y + 63, w - 36, fields, 24, muted, 400, 1.45)
        )

    b += d.t(88, 293, 400, "来源与导入", 26, blue, 700)
    b += node(88, 345, 275, "data_sources", "code UK", h=104)
    b += node(88, 530, 275, "import_runs", "source_id FK*", h=100)
    b += d.r(730, 365, 460, 220, blue)
    b += d.t(754, 382, 412, "observations", 44, white, 700, 1.3)
    b += d.t(756, 455, 410, "point_id / source_id FK\nimport_run_id FK*\nobserved_on, sst, anomaly", 25, "#f3f7ff", 400, 1.45)
    b += d.t(729, 290, 490, "观测事实", 30, blue, 700)
    b += d.t(1410, 277, 420, "海域与格心", 26, blue, 700)
    b += node(1480, 330, 350, "sea_areas", "code / name UK")
    b += node(1410, 510, 420, "monitoring_points", "area_id FK")

    b += d.t(88, 648, 400, "预警规则与触发结果", 25, teal, 700)
    b += node(88, 704, 300, "alert_rules", "threshold")
    b += node(470, 704, 320, "alerts", "rule_id FK")
    b += d.t(1050, 648, 300, "预测运行与输出", 25, blue, 700)
    b += node(1050, 704, 350, "forecast_runs", "point_id FK")
    b += node(1510, 704, 320, "forecasts", "run_id FK")

    b += d.t(88, 837, 320, "身份与访问审计", 24, muted, 700)
    b += node(88, 885, 300, "users", "role", h=100)
    b += node(600, 885, 350, "query_logs", "user_id FK*", h=100)
    b += node(1120, 885, 350, "audit_logs", "user_id FK*", h=100)
    b += d.t(1510, 893, 320, "用户外键采用SET NULL，\n保留历史行为记录。", 24, muted, 400, 1.6)
    b += d.foot("依据：database-design.md、models.py、Alembic。省略alerts/forecasts的格心外键、规则创建人与预警确认人等辅助关联。")
    pages.append({
        "title": "十二张表，围绕观测事实展开",
        "body": b,
        "note": (
            "来源：docs/database-design.md概念模型、函数依赖、数据字典；backend/app/models.py及backend/alembic/。"
            "图中完整列出十二张业务表，只绘制主要关系。外键可空项用*标注：import_runs.source_id、"
            "observations.import_run_id、alerts.observation_id、query_logs.user_id、audit_logs.user_id。"
            "标注为最大基数，不代表每个父行必有子行。省略的辅助关系包括：alerts.point_id、"
            "forecasts.point_id、alert_rules.created_by及alerts.acknowledged_by。"
            "观测业务键为(point_id, observed_on, source_id)。forecasts保留point_id和target_date冗余检索列，"
            "由数据库触发器强制与运行的格心、训练截止加步长一致；不将预测表宣称为严格第三范式。"
        ),
        "bg": white,
    })

    # Import outcome: zero is the protagonist. The proportional bar explains
    # what the 270 skipped rows actually contain; it is not 270 duplicates.
    b = d.r(0, 0, 1920, 1080, "#f6f9fc") + d.mark()
    b += d.t(88, 142, 1744, "重复导入，新增仍然是零。", 82, ink, 700, 1.25)
    b += d.t(79, 280, 360, "0", 304, blue, 700, 1.08)
    b += d.t(100, 610, 385, "条新增观测", 40, ink, 700)
    b += d.t(540, 321, 590, "173", 112, teal, 700, 1.15)
    b += d.t(544, 462, 610, "条有效海洋资料重复\n唯一键识别，保留原记录", 30, muted, 400, 1.6)
    b += d.t(1280, 321, 550, "97", 112, muted, 700, 1.15)
    b += d.t(1284, 462, 550, "行陆地掩膜缺温\n解析阶段跳过", 30, muted, 400, 1.6)
    b += d.r(544, 578, 825, 34, teal)
    b += d.r(1369, 578, 463, 34, "#c9d6e0")
    b += d.t(544, 632, 1288, "270行跳过 = 173条有效重复 + 97行缺温，并非270条重复。", 28, muted)
    b += d.t(90, 692, 1738, "每批次保存时间范围与来源URL，并保存获取时间和SHA-256，资料与运行可分别追溯。", 30, ink, 500)

    b += d.r(505, 812, 120, 2, "#92a9bf")
    b += d.t(565, 768, 58, "→", 36, muted, 400, 1)
    b += d.r(1275, 812, 132, 2, "#92a9bf")
    b += d.t(1348, 768, 56, "→", 36, muted, 400, 1)
    b += d.t(88, 760, 415, "先提交运行记录", 32, ink, 700)
    b += d.t(90, 823, 410, "pending → running\n失败也保留运行记录", 30, muted, 400, 1.5)
    b += d.r(625, 754, 650, 174, "#e4edff")
    b += d.t(651, 767, 600, "资料事务：校验后写入", 33, blue, 700)
    b += d.t(652, 826, 598, "UNIQUE(point_id, observed_on, source_id)\nON CONFLICT DO NOTHING · 保留已有资料", 24, ink, 400, 1.65)
    b += d.t(1410, 760, 420, "完成：completed", 32, ink, 700)
    b += d.t(1412, 823, 418, "格心、观测与统计一起提交\n重复导入保留原始来源", 30, muted, 400, 1.5)
    b += d.r(946, 928, 2, 28, warm)
    b += d.r(946, 954, 465, 2, warm)
    b += d.t(1434, 930, 400, "失败：回滚资料\n独立提交failed与错误", 25, warm, 500, 1.4)
    b += d.foot("实测：2026-10-26，重复日导入run_id=3，状态completed。依据：evidence/science.json、database-design.md、ocean_data.py。")
    pages.append({
        "title": "重复导入，新增仍然是零",
        "body": b,
        "note": (
            "实测来源：docs/evidence/science.json的real_duplicate_day_import：run_id=3，status=completed，"
            "records_imported=0，records_skipped=270；其中173条有效海洋资料重复，97行陆地掩膜缺温。"
            "该证据采集于2026-10-26，不宣称2026-11-08重新执行该导入。比例条按173:97绘制，表示跳过行的构成。"
            "事务来源：docs/database-design.md第4节；实现backend/app/services/ocean_data.py的import_noaa。"
            "运行记录先持久化，获取和校验文件后执行资料事务；观测UNIQUE(point_id, observed_on, source_id)"
            "与PostgreSQL ON CONFLICT DO NOTHING共同保证幂等并保留原始来源。失败后rollback资料，"
            "再以独立commit保存failed状态及错误；provenance保留时间范围、来源URL、获取时间与SHA-256，"
            "不暴露机器本地路径。"
        ),
        "bg": "#f6f9fc",
    })
    return pages
