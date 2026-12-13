# 课程要求—实现—证据追踪矩阵

证据分为代码/约束、自动化测试与真实运行三层。测试夹具只验证行为；真实数据量、下载、模型与DeepSeek调用结果必须来自 `docs/verification.md` 记录，不能由“测试通过”推定。

| 要求/课程知识点 | 需求ID | 实现位置 | 可重复验证与证据 |
|---|---|---|---|
| 需求分析、角色与业务边界 | FR-01–14、Q-01–10 | `docs/requirements.md`、`docs/api-contract.md` | 权限矩阵与实际路由对应；完整运行验收见verification |
| 概念结构设计与ER关系 | DR-01–09 | `docs/database-design.md` ER图；`backend/app/models.py` | 12张核心实体、8张阶段扩展实体及所有外键的迁移定义 |
| 逻辑结构设计、函数依赖与规范化 | DR-01–09 | `docs/database-design.md` 规范化与受控冗余说明 | 主/候选键、数据字典及触发器一致性 |
| PostgreSQL物理建库与迁移 | Q-01–02 | `backend/alembic/`、`scripts/local_database.py` | `alembic upgrade head`；`alembic check`无新增操作 |
| 实体、参照、域完整性 | DR-01–06 | `models.py` CHECK/UNIQUE/FK；初始迁移 | `test_database.py`唯一键、NaN/Inf/越界、孤儿记录测试 |
| 索引与查询设计 | FR-02–04、Q-03 | `models.py`复合索引；`api/science.py`分页/聚合/window function | 实际EXPLAIN与7次测量见evidence/query-benchmark.json及verification.md |
| 数据库视图与最小信息暴露 | FR-11、DR-07 | `8c71e90ca4bf_semantic_views_and_immutability.py`、`d1a2b3c4e5f6_forecast_grid_evaluation.py`、`f3c4d5e6a7b8_climatology_and_mhw.py`七个安全视图 | `test_safe_views_exclude_user_and_secret_fields`、`test_grid_summary_view_exposes_completed_cell_metrics`；reader读取视图成功、拒绝`users/worker_jobs`见`spatial-haversine.json` |
| 数据库触发器 | DR-05–06 | 历史坐标与预测一致性两个PL/pgSQL函数/触发器 | `test_historical_point_coordinate_trigger`、`test_forecast_target_date_trigger` |
| 多表连接与聚合 | FR-02–04、FR-08–09、FR-13 | `api/science.py`；七个v_*视图 | dashboard/series/过滤CSV API集成测试；全海域格点未加权汇总见`test_forecast_evaluation.py`；气候态/热浪见`test_marine_heatwave_service.py` |
| 事务、并发与故障恢复 | FR-05–06、DR-02 | `services/ocean_data.py`；`services/job_manager.py`；`app/worker.py`；`api/data.py` | 原子导入回滚、失败run保留、唯一去重、`SKIP LOCKED`租约、心跳与重试；`test_jobs.py`覆盖最后一次尝试失租不回写已完成run，导入/增量/单格预测在提交前执行`LeaseLostError` fencing；真实 worker 在 56/173 格 SIGKILL 后 attempt=2 接管、173/173、0 重复，见`final-empty-volume-e2e.json`；多API实例和API重启见`container-e2e.json` |
| 真实资料采集与来源追溯 | FR-05、DR-02 | `services/ocean_data.py`、`services/incremental.py`、`scripts/fetch_noaa.py`、ImportRun.provenance | `test_postgres_import_is_idempotent_and_preserves_provenance`、增量完整性/断网/修订测试；真实下载清单及checksum见verification和incremental-sync.json |
| 增量水位、成熟度与修订 | Q-07、FR-05 | `services/incremental.py`、`models.py`、`api/data.py`、`app/worker.py` | `test_incremental.py`、`test_climatology.py`；覆盖首日完整末日缺点、后缀导入不初始化、失败不推进水位；真实7天2026样本、重复同步与单日复核见`docs/evidence/incremental-sync.json` |
| CRUD与业务规则 | FR-03、FR-07、FR-12 | `api/admin.py`、`api/science.py`、Pydantic schemas | 用户生命周期、规则创建、点位不可改历史坐标、审计快照测试 |
| 登录与RBAC | FR-01 | `security.py`、`dependencies.py`、`api/auth.py` | `test_authentication_and_password_not_disclosed`、viewer403、最后管理员保护测试 |
| 数据分析与预警 | FR-07–08 | `services/alerts.py`；Alert/AlertRule表 | 边界比较、仅最新资料、重复评估不复写ack；真实预警数量见verification |
| 时间序列预测与评估 | FR-09、Q-08 | `services/forecasting.py`、`services/forecast_evaluation.py`；ForecastEvalRun/ForecastCellMetric表 | 单格数值等价红线≤10⁻⁶°C、特征/标签不看未来、间断不插值、全海域逐格可续跑及汇总口径测试；真实173格、强杀续跑与黄金格点见`forecast-grid-eval.json` |
| 自然语言数据库交互 | FR-10 | `services/ai_query.py`、`api/ai.py`、`frontend/src/types.ts` | 手动 SQL 的 `provider=manual`、`model=null` 与允许空值的 `QueryResult.model` 对齐，结果栏显示手动 SQL；合成响应回归见`frontend/src/pages/workflow-refinement.test.tsx`。2026-12-07 实测校内网关 `DeepSeek-V4.1-Flash`，API 3.105 秒，浏览器 6.944 秒，均返回 190,819/2026-01-07。证据见`deepseek-real-call.json`与`deepseek-real-call-browser.json` |
| SQL注入与越权防护 | FR-11 | `services/sql_guard.py`、独立ocean_reader、QueryLog | `tests/test_sql_guard.py`与reader拒绝写入/基础表、超时/行限制的验证 |
| 气候态导入与海洋热浪 | FR-13、DR-08、Q-09 | `scripts/build_hobday_climatology.py`、`services/climatology.py`、`services/marine_heatwaves.py`、`services/marine_heatwave_service.py`、三张新表、`v_mhw_events` | 完整/短样本校验、Hobday边界、降级零事件、导入事务与API隔离见`test_climatology*.py`、`test_marine_heatwaves.py`；真实 1991–2020 基线、63,318 行和 2,546 个事件见`climatology-mhw.json` |
| 球面距离与半径筛选 | FR-14、DR-09、Q-10 | `g4d5e6f7a8b9_ocean_haversine.py`、`api/science.py`、`sql_guard.py`、`frontend/src/SpatialFilter.tsx` | Haversine已知距离、IMMUTABLE/STRICT属性、半径API与部分参数422见`test_spatial_query.py`；真实精度/性能/权限见`spatial-haversine.json` |
| 前后端完整应用 | FR-01–14、Q-04 | `frontend/`、`backend/app/main.py` | 2026-12-13复验193项pytest、58项Vitest、TypeScript、Vite生产build通过；Edge通过本地生产构建的11项检查，桌面首页与子页和390px七页均无横溢、错误0、安全SQL、2,546条标准热浪和1,211行CSV，见`browser-verification.json`；2026-12-07最终空卷证据另存 |
| 部署、复现与课程交付 | Q-01、Q-05–06 | README、启动脚本、依赖锁、迁移、报告 | 独立 project/全新命名卷完成冷启动、真实导入、增量、173格回测、2,546事件、强杀接管、安全探针、pg_dump/pg_restore 和七页浏览器回归；见`final-empty-volume-e2e.json`、`final-empty-volume-browser.json` 与 verification |

## 自动化证据范围

`tests/test_api.py`和`tests/test_database.py`在真实PostgreSQL测试数据库上运行，所有海温行都是标记为 `SYNTHETIC_TEST_FIXTURE` 的测试资料，外层事务回滚。它们证明API/完整性/事务行为，不证明NOAA服务可用，也不证明任何预测具有物理泛化能力。科学服务测试对下载函数使用受控夹具以测试幂等与故障分支；真实远程下载与真实统计回测需要另列运行记录。

## 核验命令

从 `backend/` 执行 `uv run pytest`、`uv run ruff check app tests scripts alembic`、`uv run alembic check`。测试数据库由本地初始化脚本独立创建，名称固定为 `ocean_sentinel_test`；不要将测试配置指向正式业务库。前端检查与完整启动命令以README为准。
