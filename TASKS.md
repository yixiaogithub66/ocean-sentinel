# TASKS

> 状态：todo / doing / blocked / done。一次只推进一个 doing。

## 里程碑

- M1：第 16 周答辩保底版冻结，阻断缺陷修复、全量回归与证据打包完成。
- M2：阶段2运行加固，完成任务租约、独立 worker、多 API worker、Windows/Docker 双路径与故障恢复验收。
- M3：阶段3增量更新，完成水位、数据成熟度、官方来源回退、final 修订审计、前端水位面板与真实 2026 样本验收。
- M4：阶段4全海域预测，完成回测表/视图、冻结快照、多进程续跑、前端总览下钻与真实173格验收。
- M5：阶段5气候态与热浪，完成整文件校验、30年门槛、Hobday事件、双口径隔离、真实 1991–2020 基线导入与标准检测。
- M6：阶段6空间能力，完成受控球面距离、半径过滤、前端控件与精度/权限回归。

## 任务

### T-001 修复三年导入窗口的 API 校验冲突

- 状态：done
- 目标：网页与 API 接受 README 推荐的 2023-01-01 至 2025-12-31 单次导入。
- 验收：Pydantic 与服务层均接受 1096 天范围；服务仍执行 1000 格点、150 万行上限。
- 影响面（文件 / 接口）：`backend/app/schemas.py`、`POST /api/v1/data/import`。
- 回滚：恢复原 731 天校验。
- 依赖：无。
- 备注：`backend/tests/test_science.py`验证Pydantic与服务层范围；`backend/tests/test_api.py`另验证完整1096日HTTP请求返回202并创建同范围持久任务。

### T-002 修复预测真实失败后展示旧成功结果

- 状态：done
- 目标：预测请求返回 HTTP 错误时，不继续展示此前选中运行的成功指标与预测图。
- 验收：新增真实 HTTP 422 合成回归；失败后显示失败空态，历史运行可由用户主动重新选择。
- 影响面（文件 / 接口）：`frontend/src/pages/Forecasts.tsx`、`frontend/src/pages/analysis-refinement.test.tsx`。
- 回滚：恢复原 `runId` 保留逻辑。
- 依赖：无。
- 备注：后端失败运行未返回 `run_id` 的契约保持不变；HTTP 422时清空运行选择，历史结果须显式重新选择。前端回归覆盖真实HTTP错误响应。

### T-003 修复浏览器烟雾测试与新版预测页脱节

- 状态：done
- 目标：脚本等待当前 `.analysis-forecast-controls select`，并允许通过环境变量覆盖演示资料日与观测总数。
- 验收：脚本不再引用已废弃 `.forecast-controls`；当前脚本默认检查资料截止日 2026-01-07 和 190,819 条观测。
- 影响面（文件 / 接口）：`scripts/browser-smoke.cjs`。
- 回滚：恢复旧选择器与硬编码值。
- 依赖：安装 Playwright 或设置 `PLAYWRIGHT_MODULE_PATH`。
- 备注：2026-12-13 使用本地临时`playwright-core`和Edge复验本地生产构建，11项检查通过；首页与六个子页桌面无横溢、七页390px无横溢、脚本错误0，CSV 1,211行。证据为`docs/evidence/browser-verification.json`。

### T-004 完成阶段 1 全量代码门禁

- 状态：done
- 目标：确认本轮修改未破坏现有后端、前端、迁移和构建。
- 验收：后端 106 项通过；前端 27 项通过；TypeScript、Ruff、Alembic check、生产构建通过。
- 影响面（文件 / 接口）：全部已修改文件。
- 回滚：回滚 T-001 至 T-003。
- 依赖：项目专用 PostgreSQL 运行于 `127.0.0.1:55432`。
- 备注：浏览器烟雾与 Docker 端到端不在本轮已执行范围。

### T-005 冻结答辩保底版本并保存交付物

- 状态：doing
- 目标：在用户确认后提交本阶段修改，创建可回退 Tag，并明确 11 月演示稿的提交或打包方式。
- 验收：工作区无遗漏的已跟踪改动；Tag 指向通过全量门禁的提交；PPTX/PDF/录像有独立备份。
- 影响面（文件 / 接口）：Git 分支、Tag、交付目录。
- 回滚：保留上一提交作为回退点。
- 依赖：用户确认提交范围与交付方式。
- 备注：2026-12-07 已完成两次提交并推送到 `origin/codex/progress-deck-20261110`（`39bdf2e` 系统/文档/证据，`fe59759` 演示稿）；Tag 与最终冻结仍未创建。

### T-006 补全报告个人信息与答辩录像

- 状态：todo
- 目标：补全姓名、学号、班级、指导教师；完成 8–10 分钟答辩录像和 5 分钟现场动线。
- 验收：报告 PDF 无待填字段；录像覆盖七页、三种安全拦截和预测基线的口径说明。
- 影响面（文件 / 接口）：课程报告、录像、答辩材料。
- 回滚：不适用。
- 依赖：提交者本人提供个人信息并录制。
- 备注：该任务不能由代码代理代替完成。

### T-007 复跑真实浏览器烟雾测试

- 状态：done
- 目标：在启动 API 与前端后，使用 Edge/Playwright 实际跑通七页、CSV、安全 SQL 和手机布局。
- 验收：新增浏览器证据文件，桌面与 390px 无页面横向溢出、无脚本错误；标准30年热浪事件可见；CSV 实际返回。
- 影响面（文件 / 接口）：`.local` 浏览器证据、`docs/evidence`。
- 回滚：保留历史 `browser-verification.json`，新证据另存。
- 依赖：Playwright 可用、演示数据库已启动。
- 备注：2026-12-07 使用临时 `playwright-core` + 本机 Edge 实测。当前证据写入 `docs/evidence/browser-verification.json`，2026-10-26 历史快照保留为 `docs/evidence/browser-verification-2026-10-26.json`。七页桌面无横溢；七页390×844均无页面级横溢；安全 SQL 返回190,819；海洋热浪页显示2,546条；2026-01-01至2026-01-07 CSV 导出1,211行。首次复跑发现预测页1440px页面级横溢，已修复 `.incremental-panel` 未约束网格轨道的问题并复测通过。

### T-008 固化阶段 2 决策与多实例需求

- 状态：done
- 目标：先修订 Q-06，并新增 ADR 007，明确多实例 API、数据库租约任务和不引入 Redis/MQ 的边界。
- 验收：需求与 ADR 对任务状态、租约、心跳、重试、旧路径回退的描述一致。
- 影响面（文件 / 接口）：`docs/requirements.md`、`docs/adr.md`。
- 回滚：恢复单实例 Q-06 并删除 ADR 007。
- 依赖：阶段 1 基线已通过代码门禁。
- 备注：本任务只冻结决策，不宣称多 worker 已上线。

### T-009 扩展任务表与可空 job_id

- 状态：done
- 目标：以 expand 迁移新增 `worker_jobs`、`worker_job_items`，给 `import_runs`、`forecast_runs` 增加可空 `job_id`，不删除既有对象。
- 验收：Alembic upgrade/downgrade 往返通过；历史运行 `job_id` 保持 NULL；活动导入部分唯一索引有效；`alembic check` 无漂移。
- 影响面（文件 / 接口）：`backend/app/models.py`、`backend/alembic/versions/`。
- 回滚：downgrade 删除新增表、索引与列。
- 依赖：T-008。
- 备注：不得禁用两个既有触发器。

### T-010 实现任务状态机与 worker 骨架

- 状态：done
- 目标：实现创建/绑定、`SKIP LOCKED` 抢占、心跳、租约回收、有限重试和业务 run 状态同步；提供独立 worker 入口。
- 验收：状态映射测试、并发抢占测试、过期租约接管测试、强杀后续跑测试。
- 影响面（文件 / 接口）：`backend/app/services/job_manager.py`、`backend/app/worker.py`、测试。
- 回滚：停止 worker，保留旧 `BackgroundTasks` 路径。
- 依赖：T-009。
- 备注：切换完成前旧路径保持可回退。

### T-011 切换导入与预测到可选 worker 路径

- 状态：done
- 目标：`USE_WORKER_JOBS=true`时导入与预测事务内创建任务和业务运行，独立 worker 抢占执行；默认 false 保留旧路径。
- 验收：HTTP 任务提交不调用 `BackgroundTasks`；预测 worker 对示范格心完成并保持 `selected_mae=0.144945`；状态接口与业务运行同步。
- 影响面（文件 / 接口）：`backend/app/api/data.py`、`backend/app/api/science.py`、`backend/app/services/forecasting.py`、`backend/app/worker.py`。
- 回滚：关闭 `USE_WORKER_JOBS`。
- 依赖：T-010。
- 备注：已有真实本地 worker 预测证据 `docs/evidence/worker-jobs.json`。

### T-012 补齐 Windows 与 Compose 运行入口

- 状态：done
- 目标：本地脚本按开关启动 2 个 API worker 与独立 worker，按进程身份停止；Compose 增加 backend/web healthcheck 和 worker 服务。
- 验收：PowerShell 7 下默认与 worker 模式均启动/停止成功；无监听或项目进程残留；`docker compose config` 通过。
- 影响面（文件 / 接口）：`scripts/start-local.ps1`、`scripts/stop-local.ps1`、`compose.yaml`、`scripts/container_start.py`。
- 回滚：拆除 worker 服务并恢复单 worker 启动参数。
- 依赖：T-011。
- 备注：Docker 真实端到端尚未执行。

### T-013 补任务状态前端展示

- 状态：done
- 目标：数据管理与预测页显示任务编号、状态、尝试次数和最近心跳；无 job_id 的历史运行显示为单进程记录。
- 验收：TypeScript、27 项前端测试和生产构建通过。
- 影响面（文件 / 接口）：`frontend/src/types.ts`、`frontend/src/pages/Sources.tsx`、`frontend/src/pages/Forecasts.tsx`。
- 回滚：移除可选任务字段展示。
- 依赖：T-011。
- 备注：前端仍可兼容旧响应缺失新字段。

### T-014 运行worker强杀与租约接管

- 状态：done
- 目标：强杀 worker 后验证租约超时、接管、任务与业务状态一致、无重复预测行。
- 验收：30秒租约故障实验中任务由第2次尝试完成，3个预测步长各1行。
- 影响面（文件 / 接口）：任务运行证据、测试报告。
- 回滚：回退到 `USE_WORKER_JOBS=false`。
- 依赖：T-011、T-012。
- 备注：证据见`docs/evidence/worker-fault-recovery.json`；未覆盖导入任务与API进程重启。

### T-014B 验证 API 重启不影响运行中任务

- 状态：done
- 目标：任务运行中重启一个 API 进程，确认任务不会被旧恢复钩子标为 failed，worker继续完成。
- 验收：任务最终 completed，attempt_count 不因 API 重启增加，API 健康恢复。
- 影响面（文件 / 接口）：进程管理与运行证据。
- 回滚：回退到单 API worker模式。
- 依赖：T-011、T-012、T-014。
- 备注：真实预测运行中重启整个 backend 容器 0.88 秒；API 8.13 秒恢复健康，任务最终 completed 且 attempt 保持 1。

### T-015 完成真实 Docker 端到端

- 状态：done
- 目标：从零启动 database/backend/web/worker，验证迁移、导入、预测、冒烟、安全拦截和备份恢复。
- 验收：4 服务健康、端到端流程通过、日志与耗时归档到 verification。
- 影响面（文件 / 接口）：Compose、部署验收证据。
- 回滚：保留 Windows 原生路径。
- 依赖：Docker 引擎可用；T-012。
- 备注：空卷冷启动四服务健康 25.373 秒；真实三年导入、三步预测、安全拒绝、API 重启和备份恢复均通过，证据见 `docs/evidence/container-e2e.json`。

### T-016 收缩旧单实例与进程内任务路径

- 状态：done
- 目标：在新持久任务路径经 Windows/Docker 双路径验证后，移除开关、单实例锁、启动恢复和 `BackgroundTasks`。
- 验收：删除 `83627113`、`83627112` 运行时依赖与 `recover_interrupted_jobs`；固定 2 个 API worker + 1 个独立 worker；保留 `83627111`；全量回归通过。
- 影响面（文件 / 接口）：`backend/app/main.py`、`backend/app/api/data.py`、`backend/app/api/science.py`、配置、启动脚本、Compose、测试与文档。
- 回滚：恢复任务提交前的保底提交并重新启用旧路径；不得直接丢弃 worker 任务表资料。
- 依赖：T-014B、T-015。
- 备注：Windows 原生启动 13.88 秒，2 个 Uvicorn worker、独立 worker 与健康文件正常；旧 advisory lock 计数为 0。

### T-017 固化增量语义与数据成熟度

- 状态：done
- 目标：以 ADR 008 冻结水位、单日完整性、preliminary/final、官方主机白名单和失败不写模拟值的边界。
- 验收：ADR、需求、接口契约、架构、数据库设计与前端口径均只描述已验证能力；没有伪造 preliminary 入口。
- 影响面（文件 / 接口）：`docs/adr.md`、`docs/requirements.md`、`docs/api-contract.md`、`docs/architecture.md`、`docs/database-design.md`。
- 回滚：撤回 ADR 008 与增量接口/字段契约。
- 依赖：阶段 2 已完成。
- 备注：当前 NOAA OISST 配置来源标记为 `final`；近期 preliminary 的发布窗口没有作为已核实事实。

### T-018 新增水位、成熟度与增量任务迁移

- 状态：done
- 目标：新增 `ingestion_watermarks`，给 `import_runs` 增加 `data_maturity`，扩展 worker 任务类型并建立活动导入/增量互斥索引。
- 验收：完整基线日期 2025-12-31 才初始化水位；空库保持 NULL；模型与数据库无漂移。
- 影响面（文件 / 接口）：`backend/app/models.py`、`b9f1c3d4e2a7_ingestion_watermarks.py`、`c0a1b2c3d4e5_constraint_name_normalization.py`。
- 回滚：downgrade 删除新增列、表与任务类型约束。
- 依赖：T-017。
- 备注：迁移命名约定曾产生双重前缀；C0 负责规范化，T-024 又修复了往返时的升级缺陷。

### T-019 实现增量 worker、官方 HTTPS 白名单与修订审计

- 状态：done
- 目标：水位之后探测缺失日，逐日获取、校验并只在完整后推进；final 来源 SHA 变化时更新观测并写前后值与哈希审计。
- 验收：完整日推进、断网不污染、不完整网格拒绝、相同 SHA 不重写、旧日复核不回退水位、非官方主机被拒绝。
- 影响面（文件 / 接口）：`backend/app/services/incremental.py`、`ocean_data.py`、`job_manager.py`、`worker.py`、`api/data.py`。
- 回滚：停止 `incremental_sync` handler，恢复为仅手动导入。
- 依赖：T-018。
- 备注：另修复 ERDDAP 全范围外占位行阻断 PSL 回退，以及跨日批次 day hash 的前值查找。

### T-020 接入数据管理页水位面板

- 状态：done
- 目标：显示最新完整日、目标截止日、活动网格、缺失日期、失败原因与 final 修订累计；管理员可同步和单日复核。
- 验收：运行、空、错误与未初始化状态可区分；提交失败不假装完成；Vitest 与 TypeScript 通过。
- 影响面（文件 / 接口）：`frontend/src/pages/Sources.tsx`、`frontend/src/types.ts`、`analysis-refinement.test.tsx`。
- 回滚：移除新增面板与可选类型字段，其余导入页保持可用。
- 依赖：T-019。
- 备注：任务提交只表示已受理，完成状态由运行记录与水位复核。

### T-021 完成真实 2026 七天增量样本

- 状态：done
- 目标：在 Docker 真实数据库从 2025-12-31 水位同步 2026-01-01 至 2026-01-07。
- 验收：每天 173 个活动网格，水位推进到 2026-01-07，任务 attempt=1，失败为空。
- 影响面（文件 / 接口）：演示数据库 2026 样本、`docs/evidence/incremental-sync.json`。
- 回滚：阶段 3 前备份 `.local/backups/ocean-phase3-pre-20261206T111058Z.dump`。
- 依赖：T-019、T-020。
- 备注：run 4 / job 7 新增 1,211 条、跳过 679 条、耗时 10.253831 秒；初始探测到 339 个缺日，本次下载 7 天，剩余 332 天未下载。

### T-022 验证重复同步与单日复核

- 状态：done
- 目标：验证幂等同步与旧日单日复核不会回退水位或制造重复观测。
- 验收：重复同步 HTTP 200 / `up_to_date`；run 5 / job 8 复核新增 0，水位仍为 2026-01-07。
- 影响面（文件 / 接口）：`POST /data/incremental/sync`、`POST /data/incremental/refetch`、证据文件。
- 回滚：不适用，任务记录保留。
- 依赖：T-021。
- 备注：真实 final 值变化未出现；修订分支由合成 PostgreSQL 测试覆盖，证据明确标注。

### T-023 气候态 63,318 行导入前校验器

- 状态：done
- 目标：整文件校验 173×366 行、SHA-256、point_id 覆盖、day_of_year 完整、p90 与均值关系、`baseline_years >= 30` 才能标 standard。
- 验收：完整形状通过；重复、缺日、未知点、SHA 不符、p90 倒置和短基线均有测试。
- 影响面（文件 / 接口）：`backend/app/services/climatology.py`、`backend/tests/test_climatology.py`。
- 回滚：删除校验器；不涉及数据库写入。
- 依赖：无。
- 备注：本任务当时只使用显式合成 CSV；阶段5后续由 T-039 导入真实公开派生的 63,318 行气候态。

### T-024 补齐迁移往返与增量边界回归

- 状态：done
- 目标：在隔离测试库执行 `c0 → a8 → head`，并覆盖占位行回退及跨日批次 final 修订哈希。
- 验收：双向迁移成功；`alembic check` 无漂移；新增增量与租约回归后后端 145 项通过。
- 影响面（文件 / 接口）：`b9f1c3d4e2a7_ingestion_watermarks.py`、`ocean_data.py`、`test_incremental.py`。
- 回滚：恢复迁移脚本与解析器改动，并删除新增测试。
- 依赖：T-018、T-019、T-023。
- 备注：迁移往返在 `ocean_sentinel_test` 执行；另以一条合成 `incremental_sync` 历史任务验证带数据降级，任务行被移除、关联 import_run 保留且 job_id 置 NULL；生产演示库未 downgrade。回归同时覆盖复核不跳日、空水位初始化、未应用 SHA、preliminary→final 元数据、过期租约和跨类型任务互斥。

### T-025 Windows 原生阶段 3 冒烟

- 状态：done
- 目标：在不依赖 Docker 的 Windows 原生启动链路验证阶段 3 只读状态与 worker 运行入口。
- 验收：2 个 Uvicorn API worker、1 个独立 worker 启动；health 为 `ok/connected/worker_jobs=true`；worker 健康文件更新；增量状态可读。
- 影响面（文件 / 接口）：`scripts/start-local.ps1`、`scripts/stop-local.ps1`、`GET /data/incremental/status`。
- 回滚：停止原生进程并恢复 Docker 栈。
- 依赖：T-019、T-020。
- 备注：原生启动 14.129 秒；原生日水位为 2025-12-31、缺失 339 天，与 Docker 已推进到 2026-01-07 的库明确区分。停止后 8000/5173 无监听，Docker 四服务已恢复 healthy。

### T-026 新增全海域回测表、视图与逐格来源

- 状态：done
- 目标：以expand迁移新增`forecast_eval_runs`、`forecast_cell_metrics`、`v_forecast_grid_summary`；逐格预测使用可空`eval_run_id`与来源隔离。
- 验收：`d1a2b3c4e5f6`与`e2b3c4d5f6a7` upgrade/downgrade往返；模型无漂移；普通`/forecasts`默认不混入全海域输出。
- 影响面（文件 / 接口）：`models.py`、`d1...`、`e2...`、`api/science.py`。
- 回滚：降级删除评估来源列、逐格输出、表与视图，不触碰观测和普通单格运行。
- 依赖：阶段3完成。
- 备注：`forecast_runs.eval_run_id`只在全海域回测输出上非空，ON DELETE CASCADE。

### T-027 实现全海域并行编排与可续跑

- 状态：done
- 目标：复用`backtest_and_predict`，子进程不建数据库连接，主进程逐格原子提交预测/指标；冻结活动格点、资料截止和观测指纹。
- 验收：数值等价≤10⁻⁶°C；单格失败隔离；失租旧worker不能写；恢复只重算未完成格点；完成/失败数逐格更新。
- 影响面（文件 / 接口）：`services/forecast_evaluation.py`、`worker.py`、`services/job_manager.py`、`test_forecast_evaluation.py`。
- 回滚：停止`forecast_eval` handler，保留普通单格预测。
- 依赖：T-026。
- 备注：任务为job级租约，`worker_job_items`记录point_id结果；不宣称item独立租约。

### T-028 接入预测页全海域总览与下钻

- 状态：done
- 目标：显示运行状态、完成/失败格数、汇总MAE、耗时、逐格表格；点击格点复用单格预测详情。
- 验收：加载/空/错误/降级/旧响应兜底；提交防重复并轮询；Vitest与构建通过。
- 影响面（文件 / 接口）：`frontend/src/pages/Forecasts.tsx`、`types.ts`、`Forecasts.test.tsx`。
- 回滚：移除全海域面板，普通预测页保持。
- 依赖：T-027。
- 备注：汇总口径固定为完成格点未权均值；不是面积加权海洋均值。

### T-029 真实173格全海域回测

- 状态：done
- 目标：在真实Docker PostgreSQL 17.12、190,819条观测/1,103日/173格上通过API与worker执行horizon=3。
- 验收：173/173完成、0失败、attempt=1、4进程、耗时≤20分钟；逐格预测与指标持久化。
- 影响面（文件 / 接口）：`POST /forecasts/evaluate`、worker、`docs/evidence/forecast-grid-eval.json`。
- 回滚：保留评估运行作为历史，不删除观测。
- 依赖：T-027、T-028。
- 备注：首次真实运行job 9/run 1耗时897.128秒（14分57秒），完成173格、0失败；加固后的发布运行job 10/run 2耗时954.537秒，完成173格、0失败、4进程，`selected_mae_mean=0.191312°C`、`baseline_mae_mean=0.207756°C`。证据见`docs/evidence/forecast-grid-eval.json`。

### T-030 加固回测快照、租约与来源

- 状态：done
- 目标：修复静态审查发现的旧worker写结果、共用job_id状态污染、无冻结cutoff与部分进度不落库。
- 验收：失租测试、快照变更拒绝、部分完成计数、`eval_run_id`过滤与迁移往返通过；后端全量≥135。
- 影响面（文件 / 接口）：`forecast_evaluation.py`、`job_manager.py`、`worker.py`、`science.py`、`e2...`。
- 回滚：恢复仅job级终态检查与旧查询；不丢已完成运行。
- 依赖：T-029。
- 备注：每次格点写前以租约条件UPDATE作为fencing；冻结point_ids/data_cutoff/observation_count/sst_sum。

### T-031 新增气候态三表、第七视图与整文件导入

- 状态：done
- 目标：新增`climatology_baselines`、`climatology_daily_stats`、`mhw_events`、`v_mhw_events`；实现活动网格×366、SHA、p90≥mean、30年门槛校验。
- 验收：完整形状通过、重复SHA 409、短样本可存但不可标standard、任一失败整事务回滚、迁移往返。
- 影响面（文件 / 接口）：`models.py`、`f3...`迁移、`marine_heatwave_service.py`、`POST /data/climatology/import`。
- 回滚：降级删除热浪事件、逐日统计、基线元数据和视图；静态阈值表不变。
- 依赖：T-026。
- 备注：本任务当时未伪造导入；阶段5后续由 T-039 从 NOC/NOAA OISST 派生源取得真实 63,318 行文件。

### T-032 实现Hobday检测与双口径API

- 状态：done
- 目标：SST>逐日p90、至少5个超阈日、最多2日桥接；强度相对逐日mean；无/短基线强制降级。
- 验收：4/5日、1/2日桥接、3日分割、闰年、跨年、缺气候态、多事件与幂等重评测试；静态alerts不混入。
- 影响面（文件 / 接口）：`marine_heatwaves.py`、`marine_heatwave_service.py`、`api/science.py`、`schemas.py`。
- 回滚：隐藏`/alerts/mhw*`，保留静态阈值接口。
- 依赖：T-031。
- 备注：`v_mhw_events`只暴露标准30年基线事件；降级状态返回空列表和明确reason。

### T-033 异常监测页双标签与降级横幅

- 状态：done
- 目标：保留阈值异常/规则，新增海洋热浪标签、基线状态、检测按钮和事件表。
- 验收：baseline_unavailable、short_sample_degraded、standard无事件、standard有事件、运行错误/403与旧响应兜底均有Vitest。
- 影响面（文件 / 接口）：`frontend/src/pages/Alerts.tsx`、`types.ts`、`Alerts.test.tsx`。
- 回滚：移除新标签，静态阈值页面保持。
- 依赖：T-032。
- 备注：8 项 Vitest 覆盖降级、短样本、标准无事件/有事件、运行错误/403 和旧响应兜底；没有基线时不能显示“未发现热浪”。

### T-034 真实无基线降级与热浪集成核验

- 状态：done
- 目标：在演示Docker库验证状态为baseline_unavailable、事件0且前端不误报；不向演示库写入合成气候态。
- 验收：API状态、页面截图/浏览器或HTTP证据、reader对`v_mhw_events`权限。
- 影响面（文件 / 接口）：运行证据、verification。
- 回滚：不适用。
- 依赖：T-033。
- 备注：初始降级验收已完成：真实 Docker API 返回 `baseline_unavailable`、`detection_ready=false`、`event_count=0`、`last_evaluated_at=null`，reader 权限也已验证。后续取得公开30年派生气候态，真实标准检测另见 T-039。

### T-035 新增受控Haversine与半径API

- 状态：done
- 目标：创建IMMUTABLE/STRICT函数，SQL Guard精确放行，总览/网格/观测/CSV支持三参数半径过滤。
- 验收：已知距离≤0.5%误差；部分参数422；bbbox+球面精确过滤；迁移往返与模型无漂移。
- 影响面（文件 / 接口）：`g4...`迁移、`sql_guard.py`、`api/science.py`、`scripts/local_database.py`。
- 回滚：删除函数与API参数，前端不发送半径。
- 依赖：T-031。
- 备注：不安装PostGIS，不支持复杂多边形。

### T-036 总览与观测页坐标半径控件

- 状态：done
- 目标：总览和观测查询提供中心纬度/经度/半径，清楚显示当前空间筛选；清除后恢复原结果。
- 验收：输入校验、空/错误、提交查询、手机布局和旧响应兼容测试；不硬编码“观测站”。
- 影响面（文件 / 接口）：`Dashboard.tsx`、`Observations.tsx`、`types.ts`、相关前端测试。
- 回滚：移除控件，API参数保持可选。
- 依赖：T-035。
- 备注：`SpatialQuery.test.tsx` 9 项合成 HTTP 测试覆盖完整性/范围校验、Dashboard、清除、分页重置、CSV、失败不显示旧结果和旧响应兼容；前端只渲染后端`spatial_filter`。

### T-037 空间精度、权限与性能回归

- 状态：done
- 目标：在Docker真实库测已知距离、reader函数执行、半径+90日查询中位≤2ms目标与EXPLAIN。
- 验收：结构化证据含机器、数据量、SQL、计划、多次测量和中位/P95；未达目标如实记录。
- 影响面（文件 / 接口）：`docs/evidence/spatial-haversine.json`、verification。
- 回滚：不适用。
- 依赖：T-035、T-036。
- 备注：真实库实测 `ocean_haversine_km(0,0,0,1)=111.1950802335329 km`，半径+90日 7 次执行中位 0.339ms、nearest-rank P95 0.595ms，达到 ≤2ms 目标；`users` 与 `worker_jobs` 均 42501。该值只代表 PostgreSQL 执行，不含 HTTP/并发。证据见`docs/evidence/spatial-haversine.json`。

### T-039 真实30年逐日气候态与标准热浪检测

- 状态：done
- 目标：从公开、可核查源取得 NOAA OISSTv2.1 1991–2020 Hobday 逐日气候态，生成当前173个活动格点的严格366日CSV，导入演示库并执行真实事件检测。
- 验收：源STAC、许可、快照和SHA可追溯；63,318行、173点、366日、无NaN、`p90>=mean`；`is_standard_30y=true`；真实检测173/173点、0降级；视图、reader和静态告警隔离。
- 影响面（文件 / 接口）：`scripts/build_hobday_climatology.py`、`POST /data/climatology/import`、`POST /alerts/mhw/evaluate`、`docs/evidence/climatology-mhw.json`。
- 回滚：删除该基线时逐日统计与事件随外键级联删除；观测、静态阈值和空间能力不受影响。
- 依赖：T-031、T-032、T-034。
- 备注：NOC发布、NOAA OISST v2.1派生的1991–2020 Hobday气候态，CC0 1.0，Icechunk快照`10PM3631NPNXBCH5SAN0`；CSV SHA-256 `1d743e6ee83285ce48efc58ba8cda00f016adb87e4d727f99707ee94896aa845`。真实检测生成2,546个事件，最长201天，资料截止2026-01-07。上游Hobday百分位没有用30年原始场独立重算。

### T-038 最终双路径门禁与交付收口

- 状态：done
- 目标：后端≥160、前端≥36、Ruff/TS/Alembic/Compose通过；真实Docker四服务、阶段4/5/6集成证据齐全。
- 验收：全量门禁、迁移往返、权限探针、真实173格最终运行；更新README/TASKS/PROGRESS/verification/traceability。
- 影响面（文件 / 接口）：全部最终改动与证据。
- 回滚：保留阶段3 Tag/dump作为回退点。
- 依赖：T-030、T-034、T-037、T-039。
- 备注：当时门禁为后端184项pytest、前端53项Vitest；后续阻断缺陷修复把最终门禁更新为192/54，见T-040。Docker四服务healthy，web已重建；迁移往返`head→e2→head`通过。未获用户确认，未commit、push或Tag。

### T-040 修复三个阻断缺陷并完成最终复验

- 状态：done
- 目标：修复任务终态回写、水位不完整初始化和失租旧worker写入三项P1缺陷，并处理增量范围、回测快照、热浪缺口、CSV公式前缀等P2/P3问题。
- 验收：新增回归覆盖最后一次尝试失租不回写已完成run、尾部不完整/后缀导入不初始化水位、失租fencing、非默认增量范围422、快照值互换、无观测点与观测缺口、CSV空白前缀公式；全量门禁、Docker重建和真实浏览器回归通过。
- 影响面（文件 / 接口）：`services/job_manager.py`、`worker.py`、`ocean_data.py`、`incremental.py`、`forecasting.py`、`forecast_evaluation.py`、`marine_heatwave_service.py`、`api/science.py`、`api/data.py`、`alembic/versions/b9...`、对应测试与文档。
- 回滚：保留当前工作树；不得回退已完成业务run保护、水位完整性证明或提交前租约校验。
- 依赖：T-038、T-039。
- 备注：2026-12-07后端192项pytest、前端54项Vitest通过；最终空卷E2E见T-041。报告页数及当前代码门禁见T-045；个人信息、录像、T-005 Tag仍待完成。

### T-041 最终空命名卷端到端闭环

- 状态：done
- 目标：在独立 Compose project 和全新命名卷上完成冷启动、迁移、真实三年导入、2026 七天增量、173 格全海域回测、30 年气候态/热浪、Haversine、worker 强杀接管、安全探针、备份恢复与浏览器回归。
- 验收：四服务 healthy；190,819 行/1,103 日；173/173 回测 0 失败；63,318 行气候态、2,546 事件、0 降级；API/reader 安全探针通过；pg_dump/pg_restore 全指标一致；七页桌面与 390px 0 横溢、0 脚本错误。
- 影响面（文件 / 接口）：`docs/evidence/final-empty-volume-e2e.json`、`docs/evidence/final-empty-volume-browser.json`、`scripts/browser-smoke.cjs`、README/verification/traceability/PROGRESS。
- 回滚：保留当前演示栈和 `ocean-sentinel_pgdata`；E2E 使用独立 project `ocean-sentinel-e2e-20261207`，可单独 `docker compose -p ... down -v` 清理。
- 依赖：T-040、Docker Engine、NOAA/NOC 网络源、本机 Edge + Playwright。
- 备注：含镜像构建 65.861 秒；真实导入 210.964 秒；增量 15.158 秒；horizon=3 回测 911.887 秒；MHW 1.556 秒；worker 在 56/173 格时 SIGKILL，租约到期后 attempt=2 接管，最终 173/173、0 重复；最终 dump 3,197,724 字节、SHA-256 `f92b9019…`，恢复后全部计数一致。未调用 DeepSeek；未做断电级持久性或并发吞吐基准。

### T-042 真实 DeepSeek 调用与安全边界

- 状态：done
- 目标：通过应用自身的 AI 查询接口和浏览器页面调用配置的真实 DeepSeek 网关，验证自然语言规划、SQL 白名单执行、结果解释、审计和写操作拒绝。
- 验收：API 与浏览器均返回真实模型名、生成 SQL、数据库结果和解释；结果与数据库一致；写操作请求被拒绝并落审计；证据不记录 API Key。
- 影响面（文件 / 接口）：`POST /api/v1/ai/query`、`GET /api/v1/ai/status`、`GET /api/v1/ai/history`、`docs/evidence/deepseek-real-call*.json`。
- 回滚：不涉及数据库结构；删除本次查询审计记录即可，不修改观测和模型配置。
- 依赖：T-041、已配置的校内网关密钥、当前演示栈。
- 备注：模型 `DeepSeek-V4.1-Flash`；API query id 20 端到端 3.105 秒、SQL 87.79 ms；浏览器 query id 23 端到端 6.944 秒；删除请求 query id 21 被 400 拒绝并记为 blocked。该结果只证明当前连通性与工作流，不是模型质量或对抗鲁棒性基准。

### T-043 课程设计报告与期末答辩材料

- 状态：done
- 目标：按2026年秋课程指南完成系统设计与开发报告，并生成可直接用于期末答辩的逐页材料。
- 验收：课程报告为1.0–1.5万字，涵盖需求、数据字典、DFD、ER、规范化、实现、测试与运维。答辩材料包含演示文稿、PDF和讲稿。T-045复核表达与版式，最终数字以`docs/evidence/report-render.json`为准。
- 影响面（文件 / 接口）：`docs/course-report.md`、`docs/海温智测课程设计报告.pdf`、`docs/presentation/海温智测-期末答辩.pptx`、`docs/presentation/海温智测-期末答辩.pdf`、`docs/presentation/期末答辩-讲稿.md`、`docs/media/final/`。
- 回滚：删除新增的答辩PPT、讲稿与媒体目录即可；报告改动可通过版本控制回退，不影响数据库结构。
- 依赖：T-040、T-041、T-042；课程指南`数据库系统原理课程设计指南-2026年秋`。
- 备注：已写入姓名`易潇`、学号`2453783`；班级、指导教师和8–10分钟完整演示录像仍待提交者确认/完成。报告和PPT均保留AI辅助披露。后续更正与验证见T-044。

### T-044 校正建库脚本、报告数据流图与热浪执行说明

- 状态：done
- 目标：使独立 SQL 建库与当前迁移一致，给出可独立阅读的业务数据流图，统一报告、答辩页和讲稿中的执行职责。
- 验收：在独立 PostgreSQL 17 空库分别执行脚本和迁移，核对版本、结构与参考数据。报告保留 1.0–1.5 万汉字，图中标出外部实体、处理、数据存储和带名称的流向。生成物准确描述 API 同步检测与 worker 任务，逐页检查导出布局。
- 影响面（文件 / 接口）：`database/`、SQL 校验、`docs/course-report.md`、报告与答辩生成脚本、期末材料、验证记录。
- 回滚：按本次变更范围恢复脚本与文稿，从备份恢复本地演示文稿，验证库独立销毁。
- 依赖：T-043，PostgreSQL 17、Alembic、报告及演示文稿渲染环境。
- 备注：在当前功能分支完成，未碰演示数据库、真实观测和密码配置。班级/指导教师/录像仍由T-006处理。

### T-045 使用中文表达词性审查优化课程报告

- 状态：done
- 目标：依据 `chinese-pos-expression-audit` 检查课程报告的主谓宾、修饰范围、动宾搭配和段落衔接，优化全文措辞。
- 验收：先完整阅读报告，逐处核对主体/动作/对象及依据；修改保留原技术事实、条件和结论强度，正文结构不变；汉字数不超过15,000；重建报告PDF和哈希证据，并核对版面及最终文件。
- 影响面（文件 / 接口）：`docs/course-report.md`、报告PDF、`docs/evidence/report-render.json`、`docs/verification.md`、TASKS、PROGRESS。
- 回滚：仅回退本任务修改的报告文案、报告PDF、渲染证据和任务记录。
- 依赖：T-043、T-044，课程设计报告现稿与 `chinese-pos-expression-audit`。
- 备注：使用技能六课方法进行逐段最小改写；保留必要的科学边界与证据限定。最终源稿计14,702个汉字，PDF 23页、17个书签、50个链接、3张真实截图，23页逐页渲染复核通过；源稿/PDF/builder哈希均与report-render证据一致。后端193项、前端58项测试、TypeScript、Vite build、Ruff、Alembic和Prettier通过。生成与渲染检查文件位于`.local/report-t045/`。

### T-046 修复趋势图缺日被压缩的问题

- 状态：done
- 目标：趋势图按连续日历显示日期，缺失日期保留空值并断线，不插值。
- 验收：覆盖中间缺日、窗口首尾缺日、跨月闰日和空序列；前端回归通过。
- 影响面（文件 / 接口）：`frontend/src/charts.tsx`、`frontend/src/pages/Dashboard.tsx`、`frontend/src/charts.test.ts`。
- 回滚：恢复按API已有观测日期压缩横轴的实现。
- 依赖：无。
- 备注：不改API契约；Dashboard窗口截至最新资料日并含当日，按UTC逐日补空值。相关前端测试58项通过。

### T-047 复验三年导入与预测失败处理，校正手动SQL响应类型

- 状态：done
- 目标：确保1096日推荐导入可通过API创建任务；HTTP预测请求失败时隐藏旧运行结果；共享AI查询响应正确表达手动SQL的空模型字段。
- 验收：API回归验证2023-01-01至2025-12-31、1096日和HTTP 202入队；前端HTTP 422回归确认失败后旧指标隐藏、历史运行需主动恢复；手动SQL返回`model:null`并在界面显示“手动 SQL”。
- 影响面（文件 / 接口）：`backend/tests/test_api.py`、`frontend/src/pages/Forecasts.tsx`、`frontend/src/types.ts`、`frontend/src/pages/AI.tsx`、前端回归、`docs/api-contract.md`。
- 回滚：回退本次入队测试、手动查询类型及展示、相关回归与契约说明。
- 依赖：无。
- 备注：2026-12-13完整回归为后端193 passed、前端58 passed；接口契约以实际HTTP响应为准，`trained_until`、`error_message`等已是可空字段。
