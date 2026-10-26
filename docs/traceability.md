# 课程要求—实现—证据追踪矩阵

证据分为代码/约束、自动化测试与真实运行三层。测试夹具只验证行为；真实数据量、下载、模型与DeepSeek调用结果必须来自 `docs/verification.md` 记录，不能由“测试通过”推定。

| 要求/课程知识点 | 需求ID | 实现位置 | 可重复验证与证据 |
|---|---|---|---|
| 需求分析、角色与业务边界 | FR-01–12、Q-01–06 | `docs/requirements.md`、`docs/api-contract.md` | 权限矩阵与实际路由对应；完整运行验收见verification |
| 概念结构设计与ER关系 | DR-01–07 | `docs/database-design.md` ER图；`backend/app/models.py` | 12实体与所有外键的迁移定义 |
| 逻辑结构设计、函数依赖与规范化 | DR-01–06 | `docs/database-design.md` 规范化与受控冗余说明 | 主/候选键、数据字典及触发器一致性 |
| PostgreSQL物理建库与迁移 | Q-01–02 | `backend/alembic/`、`scripts/local_database.py` | `alembic upgrade head`；`alembic check`无新增操作 |
| 实体、参照、域完整性 | DR-01–06 | `models.py` CHECK/UNIQUE/FK；初始迁移 | `test_database.py`唯一键、NaN/Inf/越界、孤儿记录测试 |
| 索引与查询设计 | FR-02–04、Q-03 | `models.py`复合索引；`api/science.py`分页/聚合/window function | 实际EXPLAIN与7次测量见evidence/query-benchmark.json及verification.md |
| 数据库视图与最小信息暴露 | FR-11、DR-07 | `8c71e90ca4bf_semantic_views_and_immutability.py`五个视图 | `test_safe_views_exclude_user_and_secret_fields`；reader权限拒绝基本表另见verification |
| 数据库触发器 | DR-05–06 | 历史坐标与预测一致性两个PL/pgSQL函数/触发器 | `test_historical_point_coordinate_trigger`、`test_forecast_target_date_trigger` |
| 多表连接与聚合 | FR-02–04、FR-08–09 | `api/science.py`；五个v_*视图 | dashboard/series/过滤CSV API集成测试；查询实例见报告 |
| 事务、并发与故障恢复 | FR-05–06、DR-02 | `services/ocean_data.py`；`api/data.py`；`main.py` | 原子导入回滚、失败run保留、唯一去重、启动恢复；advisory lock保护单实例与最后管理员 |
| 真实资料采集与来源追溯 | FR-05、DR-02 | `services/ocean_data.py`、`scripts/fetch_noaa.py`、ImportRun.provenance | `test_postgres_import_is_idempotent_and_preserves_provenance`；真实下载清单及checksum见verification |
| CRUD与业务规则 | FR-03、FR-07、FR-12 | `api/admin.py`、`api/science.py`、Pydantic schemas | 用户生命周期、规则创建、点位不可改历史坐标、审计快照测试 |
| 登录与RBAC | FR-01 | `security.py`、`dependencies.py`、`api/auth.py` | `test_authentication_and_password_not_disclosed`、viewer403、最后管理员保护测试 |
| 数据分析与预警 | FR-07–08 | `services/alerts.py`；Alert/AlertRule表 | 边界比较、仅最新资料、重复评估不复写ack；真实预警数量见verification |
| 时间序列预测与评估 | FR-09 | `services/forecasting.py`；ForecastRun/Forecast表 | 特征/标签不看未来、间断不插值、验证集选模和校准不使用测试误差；真实指标见verification |
| 自然语言数据库交互 | FR-10 | `services/ai_query.py`、`api/ai.py` | DeepSeek实际调用证据单独记录，失败时503；无Key不伪造结果 |
| SQL注入与越权防护 | FR-11 | `services/sql_guard.py`、独立ocean_reader、QueryLog | `tests/test_sql_guard.py`与reader拒绝写入/基础表、超时/行限制的验证 |
| 前后端完整应用 | FR-01–12、Q-04 | `frontend/`、`backend/app/main.py` | TypeScript、生产build通过；真实Edge流程见evidence/browser-verification.json |
| 部署、复现与课程交付 | Q-01、Q-05–06 | README、启动脚本、依赖锁、迁移、报告 | 干净环境启动步骤、实际版本/命令与已知限制见verification |

## 自动化证据范围

`tests/test_api.py`和`tests/test_database.py`在真实PostgreSQL测试数据库上运行，所有海温行都是标记为 `SYNTHETIC_TEST_FIXTURE` 的测试资料，外层事务回滚。它们证明API/完整性/事务行为，不证明NOAA服务可用，也不证明任何预测具有物理泛化能力。科学服务测试对下载函数使用受控夹具以测试幂等与故障分支；真实远程下载与真实统计回测需要另列运行记录。

## 核验命令

从 `backend/` 执行 `uv run pytest`、`uv run ruff check app tests scripts alembic`、`uv run alembic check`。测试数据库由本地初始化脚本独立创建，名称固定为 `ocean_sentinel_test`；不要将测试配置指向正式业务库。前端检查与完整启动命令以README为准。
