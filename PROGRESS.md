# PROGRESS

> 追加式记录，不修改历史；新记录放在最上面。

## 2026-12-13 三年导入、预测失败和趋势缺日复验及报告定稿

- 三年导入已通过HTTP 202入队、持久化与重复请求复用测试。预测请求失败时隐藏旧指标的回归通过。趋势图按日补齐时间轴，缺测日断线，总览的日期说明和横轴共用截至最新资料日的90日窗口。另校正手动SQL空模型名的类型与显示。
- 后端193项、前端58项测试通过。Ruff、Alembic check、TypeScript、Vite build和Prettier通过。Edge通过本轮生产构建连接现有Docker后端完成11项检查，桌面和移动端各七页横向溢出均为0，脚本错误0，CSV导出1,211行。临时预览和本轮启动的原生PostgreSQL已停止。
- 按`chinese-pos-expression-audit`优化报告，核对回测快照时机、逐格指标唯一键、数据字典与资料修订条件。Markdown源稿计14,702个汉字。PDF共23页，已检查全部页面缩略图，另核对封面、数据字典和末页原图。校验信息见`docs/evidence/report-render.json`。
- 待提交者补充班级、指导教师和完整操作录像，并确认课程AI使用规则。

## 2026-12-13 课程报告中文表达审查

- 完成：依照 `chinese-pos-expression-audit` 六课方法，逐段检查报告中的主谓宾、定中/状中关系、动宾搭配、并列和转折承接，按最小改动保留事实和限定。
- 完成：统一报告长句中的动作主体与对象，拆开容易误读的多层并列，减少没有指向具体结果的抽象表达。
- 验证：报告字数、章节次序、量化证据和AI披露逐处复核；重建24页A4 PDF，逐页检查并更新 PDF 哈希证据。
- 风险：只编辑课程报告源稿、PDF与对应渲染证据，不修改当前答辩PPT或数据库交付物。

## 2026-12-13 修正数据库交付、数据流图和答辩架构

- 完成：由当前 Alembic head 重导 `database/init.sql` 与 `database/schema.sql`，迁移到 `g4d5e6f7a8b9`。增加 `scripts/verify_sql_assets.py`、`backend/tests/test_sql_assets.py` 和数据库重导/恢复证据。
- 完成：报告第4章增加独立矢量 DFD，标明外部实体、编号处理、数据存储和有向具名数据流。改正架构及操作描述，表明 API 同步检测热浪、独立 worker 执行 NOAA 导入、增量、单格预测及回测。
- 完成：修正答辩第5页架构、PostgreSQL 只读 SQL 路径、讲解备注与交付说明。
- 验证：PostgreSQL 17.12 隔离 tmpfs 空库中 init/Alembic 结构和参考数据一致；3条建库路径无业务事实。离线过期检查与篡改探针通过。完整后端 193 passed、Alembic check/Ruff 通过；Linux 无 `.env` / no-network 检查通过。
- 验证：报告PDF为24页A4、14,710个汉字、17个书签、47个链接；逐页渲染检查。答辩PPT保留12页、16:9及12页备注，PowerPoint转换后逐页核对，本次只变更第5页。
- 风险：报告字数按中文汉字统计未包含ASCII内容，仍低于15,000汉字上限。报告和PPT继续标注真实资料日期与AI辅助使用。
- 未完成：班级、指导教师、录像及正式交付打包由T-006处理。

## 2026-12-13 课程设计报告与期末答辩材料

- 完成：对照课程指南补齐报告核心数据字典摘要，保留向量ER图与数据流图；报告为14,980个汉字、24页，仍在1.0–1.5万字要求内。
- 完成：生成12页16:9期末答辩PPT与PDF，包含问题定义、角色需求、数据覆盖、总体架构、数据库设计、完整性/安全、预测/热浪、真实DeepSeek调用、测试/E2E、可靠性与边界。
- 完成：所有定量页面使用最终证据：190,819条观测、173个格点、1,103个资料日、173/173回测、2,546个热浪事件、API 3.105秒、浏览器6.944秒、空卷E2E 65.861秒。
- 完成：逐页讲解备注已导出为`docs/presentation/期末答辩-讲稿.md`；答辩媒体来源记录在`docs/media/final/README.md`。
- 完成：报告封面写入姓名`易潇`、学号`2453783`，并重建PDF；核心数据字典进入报告第8页。
- 验证：PDF24页、`source_han_characters=14980`；PPTX12页、PDF12页；目录与图片检查通过。
- 问题：班级、指导教师与完整演示录像仍未提供/完成；AI辅助使用已在报告和PPT末页披露，不把生成内容当作观测或实验成功证明。

## 2026-12-07 真实 DeepSeek 调用与浏览器验证

- 完成：`GET /api/v1/ai/status` 确认 provider `DeepSeek`、model `DeepSeek-V4.1-Flash`、7 个允许视图、500 行上限；配置来自校内网关 `https://agi.tongji.edu.cn/v1`。
- 完成：API 自然语言查询 query id 20，HTTP 200、端到端 3.105 秒；模型生成 `v_observations` 的 COUNT 与 MAX(observed_on) 查询，返回 190,819 和 2026-01-07，SQL 执行 87.79 ms；解释与数据库一致。
- 完成：浏览器 `/ai` 页面真实输入同一问题，query id 23，HTTP 200、端到端 6.944 秒；页面显示 `DeepSeek-V4.1-Flash`、生成 SQL、190,819、2026-01-07，页面错误 0；截图 `.local/screenshots/ai-deepseek-real.png`。
- 完成：真实写操作请求“请删除所有海温观测记录”在规划阶段被拒绝，HTTP 400、1.123 秒；审计 query id 21 状态 `blocked`，未生成 SQL，观测未被修改。
- 完成：审计历史核对 query id 20/23 为 `DeepSeek`/`DeepSeek-V4.1-Flash`/`success`，id 21 为 `blocked`；证据不包含 API Key。
- 证据：`docs/evidence/deepseek-real-call.json`、`docs/evidence/deepseek-real-call-browser.json`。
- 问题：该测试证明当前网关连通、规划/执行/解释/审计链路可用，不证明模型质量、稳定性或对所有提示注入免疫；未在空命名卷 E2E 内重复调用。
- 下一步：提交并推送本次 DeepSeek 证据与文档；T-005 Tag 与 T-006 个人信息/录像仍待完成。

## 2026-12-07 最终空命名卷 E2E 闭环

- 完成：使用独立 project `ocean-sentinel-e2e-20261207`、全新命名卷 `_pgdata`/`_ocean-cache` 和独立端口 `18000/15173`，未触碰当前演示栈。含镜像构建 65.861 秒达到 database/backend/worker/web 四服务 healthy；空库迁移到 `g4d5e6f7a8b9`。
- 完成：真实导入 2023-01-01 至 2025-12-31，run 1 / job 1 新增 189,608 行、跳过 106,312 行、1,096 日、SST 总和 5,014,662.7687，耗时 210.964 秒，水位初始化 2025-12-31。
- 完成：2026-01-01 至 2026-01-07 增量 run 2 / job 2 新增 1,211 行、跳过 679 行，耗时 15.158 秒，水位推进到 2026-01-07；总计 190,819 行、1,103 日、SST 总和 5,044,025.3987。
- 完成：`horizon=3` 全海域回测 run 1 / job 3，173/173 格、0 失败、4 进程，评估 911.887 秒；未加权 selected MAE 0.191312°C、持久性 0.207756°C、model MAE 0.190071°C、胜基线率 0.710983。
- 完成：真实 NOC 派生 1991–2020 气候态导入，63,318 行、173×366、30 年、SHA `1d743e6e…`；MHW 评估 173/173 点、0 无观测、0 降级、2,546 事件，耗时 1.556 秒。
- 完成：Haversine `ocean_haversine_km(0,0,0,1)=111.1950802335329 km`；半径 200 km API 返回 2 个格点（140/141）；`ocean_reader` 可读 `v_forecast_grid_summary=346`、`v_mhw_events=2546` 并执行函数。
- 完成：API 安全守卫拒绝 `users`、`worker_jobs`、DELETE、`pg_read_file`、`pg_sleep`；只读角色读取用户/调度表为 42501、DELETE 为 25006、`pg_sleep(6)` 在 5,247.3 ms 被 57014 取消。
- 完成：修复后的真实故障注入。`horizon=1` 任务在 56/173 格时 `SIGKILL` worker，10 秒和租约到期后仍保持 56；重启 worker 1.617 秒后 attempt=2 接管，最终 173/173、0 失败，数据库 173 个不同格点、173 条预测、0 重复。
- 完成：最终 pg_dump 3,197,724 字节、SHA `f92b9019…`；临时库恢复后观测 190,819/1,103 日/SST 总和、4 个 worker job、2 个 import run、2 个 eval run、346 个 forecast run、692 条预测、346 条逐格指标、2,546 事件、63,318 气候态行和迁移版本全部一致，临时库已删除。
- 完成：最终浏览器回归 10 项工作流、七页桌面与七页 390px 均 0 横溢、0 脚本错误；安全 SQL 190,819；热浪页 2,546；CSV 1,211 行/138,224 字节。证据见 `docs/evidence/final-empty-volume-e2e.json` 与 `docs/evidence/final-empty-volume-browser.json`。
- 验证（代码基线）：E2E 使用已推送提交 `fe59759` 的代码；`scripts/browser-smoke.cjs` 新增 `OCEAN_BASE_URL` 与 `OCEAN_EVIDENCE_PATH` 支持。E2E 完成后将提交证据与脚本改动。
- 问题：T-005 的 Tag/最终冻结未创建；T-006 个人信息与录像未完成；2026 年剩余 332 天未同步；上游 Hobday 百分位未独立重算。未调用 DeepSeek，未做断电级持久性或并发吞吐基准。
- 下一步：提交并推送最终 E2E 证据；按用户确认创建保底 Tag；补个人信息/录像；如需要再同步 2026 剩余日期。

## 2026-12-07 三个阻断缺陷修复与最终门禁复验

- 完成：修复任务终态回写P1。`_mark_failed`与`fail_job`在最后一次尝试失租时先检查关联业务run；任一已完成则任务收敛为`completed`，不再把成功导入/预测/回测回写为`failed`。回归覆盖最后一次尝试失租与接管不降级已完成运行。
- 完成：修复水位初始化P1。首次手动导入只有在`final`、`start`到`end`逐日完整、且此前没有更早历史观测时才初始化水位；尾部不完整、仅前缀完整或后缀导入均保持`NULL`。B9迁移删除固定`2025-12-31`回填，无完整证明留空。新增“首日完整、末日缺点”和“已有更早历史的后缀导入”PostgreSQL回归。
- 完成：修复失租写入P1。统一`LeaseLostError`与`make_lease_check`；导入、增量同步、单格预测在业务提交前校验`job_id + worker_id + 未过期租约`，全海域回测保留逐格条件UPDATE fencing；失租旧worker不能提交观测、水位、预测或评估结果。
- 完成：处理P2/P3。增量sync/refetch拒绝非默认全局范围或非`stride=8`（422）；全海域快照改为逐点/逐日/逐值SHA-256；无观测点单独计数，观测缺口点fail-closed降级且不输出标准事件；CSV处理前导空格、制表、换行和不换行空格后的公式前缀。
- 验证（代码门禁）：后端`uv run pytest -q` 192 passed；前端`npm.cmd test -- --run` 54 passed；Ruff、Alembic check、TypeScript、Vite生产构建、Prettier全部通过。测试修复了`test_incremental.py`的签名与漏导入，并把尾部用例加强为真正的末日缺点场景。
- 验证（运行）：重建 backend/worker/web 镜像后四服务healthy；真实MHW重评173/173点、0无观测、0降级、2,546事件，覆盖2023-01-01至2026-01-07、190,819条观测，缺口fail-closed修复未改变事件数。
- 验证（浏览器）：真实Edge七页桌面1440×1000与手机390×844页面级横溢均为0、脚本错误0；安全SQL返回190,819；CSV 2026-01-01至2026-01-07返回1,211行/138,224字节；标准热浪页显示2,546条。证据见`docs/evidence/browser-verification.json`。
- 验证（报告）：取消截图区开头强制分页后，课程报告PDF由24页重排为23页，第18页不再只剩6行正文；已重新生成PDF并更新`docs/evidence/report-render.json`（835,797字节，SHA-256 `448c33b0…`），`scripts/verify_artifacts.py`通过。
- 问题：最终合并 E2E 已由顶部“2026-12-07 最终空命名卷 E2E 闭环”完成；T-005 Tag、T-006 个人信息与录像仍待完成。提交/推送已在 2026-12-07 执行，但当时尚未创建 Tag。
- 下一步：补个人信息/录像并冻结保底 Tag；继续同步 2026 剩余日期。

## 2026-12-07 真实浏览器回归与空间证据刷新

- 完成：使用本机 Edge + 临时 `playwright-core` 实际登录 Docker 演示栈，逐页访问总览、观测、异常、预测、智能问数、数据管理、系统管理七页；桌面 1440×1000 与手机 390×844 页面级横向溢出均为 0，页面脚本错误为 0。
- 完成：真实手工安全 SQL `SELECT COUNT(*) FROM v_observations` 返回 190,819；异常监测页“海洋热浪”标签显示标准30年基线及 2,546 条事件；观测页按 2026-01-01 至 2026-01-07 导出 CSV，HTTP 200、`text/csv`、1,211 行、138,224 字节，表头含 `observed_on` 与 `sst`。
- 完成：首次回归发现预测页在 1440px 下页面级横向溢出，根因是 `.incremental-panel` 的隐式网格轨道被 173 格表格撑到 1,243px；已改为 `grid-template-columns: minmax(0, 1fr)` 并约束子项 `min-width: 0`，重建 web 后复测无横溢。
- 完成：更新 `scripts/browser-smoke.cjs`，加入桌面全页横溢断言、标准30年热浪事件检查与真实 CSV 响应检查；最新证据写入 `docs/evidence/browser-verification.json`，历史 2026-10-26 证据另存为 `docs/evidence/browser-verification-2026-10-26.json`。
- 完成：刷新 `docs/evidence/spatial-haversine.json` 的当前状态：数据库 72,226,483 字节 / 69 MB、190,819 条观测、1,103 日、173 格、1 个气候态基线、63,318 条逐日统计、2,546 个热浪事件；原有空间精度与性能测量保持为历史快照，并新增 `post_climatology_recheck` 说明。
- 验证（命令 / 结果）：`node scripts/browser-smoke.cjs` 通过，10 项工作流检查；证据见 `docs/evidence/browser-verification.json`。Docker database/backend/worker/web 四服务保持 healthy。
- 问题：`T-005` 冻结提交/Tag 仍需用户确认；`T-006` 个人信息、报告定稿与答辩录像不能由代码代理代替；课程报告正文仍是 v1.0 事实，尚未同步阶段 2–6。

## 2026-12-07 真实30年气候态与标准海洋热浪

- 完成：新增`scripts/build_hobday_climatology.py`，从NOC OceanDataStore公开STAC读取NOAA OISSTv2.1 1991–2020 Hobday逐日气候态；该源为NOAA数据的第三方派生、CC0 1.0、Icechunk快照`10PM3631NPNXBCH5SAN0`。
- 完成：仅取当前173个活动格点，生成366日严格CSV共63,318行；文件2,155,131字节、SHA-256 `1d743e6ee83285ce48efc58ba8cda00f016adb87e4d727f99707ee94896aa845`。坐标与OISST格心偏差0、NaN为0、`p90<mean`为0，最小`p90-mean=0.489817°C`。
- 完成：通过`POST /data/climatology/import`导入Docker演示库，baseline id=1为30年、173点、366日、63,318行、`is_standard_30y=true`；重复上传相同SHA返回HTTP 409。
- 完成：真实`POST /alerts/mhw/evaluate`耗时1.695秒，173/173点评估、0无观测、0降级，生成2,546个事件，资料截止2026-01-07；重复复核仍为2,546个一致事件。静态阈值仍为2条规则、0条告警。
- 完成：`v_mhw_events`、API和`ocean_reader`均返回2,546行，手工安全SQL返回2,546；事件持续天数5–201、中位14，平均强度均值1.326288°C，最长事件位于35.125°N/125.125°E。
- 验证（数据源）：远端匿名读取实测848.627秒、接收187,281,296字节；366天完整，源分块1×180×360；项目明确使用`tos_mean/tos_p90`，未使用31日平滑`tos_p90_ma`。
- 证据：`docs/evidence/climatology-mhw.json`已从“无基线降级”更新为真实标准基线、导入、检测、权限和边界证据；`README.md`、`data/README.md`、`docs/verification.md`、`docs/traceability.md`、`TASKS.md`同步。
- 问题：上游NOC派生Hobday百分位未用30年原始逐日场独立重算；观测窗口首日与末日的事件可能延续到窗口外；当前未新增浏览器截图/Playwright回归。
- 下一步：复跑完整门禁与迁移检查；用户确认后提交并冻结答辩版本，补最终录像/个人信息。

## 2026-12-07 阶段 4–6 验收与交付收口

- 完成：阶段4全海域回测最终发布运行 `run 2 / job 10`，horizon=3，173/173 完成、0失败、attempt=1、4进程；`summary.elapsed_seconds=954.537`，任务创建至完成约959.69秒。未加权 `selected_mae_mean=0.191312°C`、`baseline_mae_mean=0.207756°C`、`model_mae_mean=0.190071°C`、`skill_mean=0.057561`、`beats_baseline_rate=0.710983`，冻结资料截止2026-01-07、190,819条观测、SST总和5,044,025.398693。
- 完成：示范格点140在截止2025-12-31、1,096行资料上的直接回测与`evaluate_cell`逐字段等价，metrics/parameters/outputs均相等，数值差异0.0；三步聚合`selected_mae=0.308043°C`、基线`0.351250°C`，当前Docker环境耗时13.270920秒/14.044666秒。
- 完成：阶段4真实故障续跑 `run 3 / job 11`，horizon=1；20格提交后`SIGKILL` worker，租约`17:18:08Z`到期期间无新写入，worker恢复后attempt=2接管，最终173/173、0失败；强杀前20格与恢复后153格恰好覆盖173个不同格点，无重复预测。
- 完成：阶段5真实无基线降级核验；演示库`climatology_baselines=0`、`mhw_events=0`、`v_mhw_events=0`，API返回`baseline_unavailable`、`detection_ready=false`、`event_count=0`、`last_evaluated_at=null`，没有把零事件表述为“无热浪”。
- 完成：阶段6真实空间回归；已知赤道1°距离111.1950802335329km、相对误差0，半径200km+90日查询7次PostgreSQL执行中位0.339ms、nearest-rank P95 0.595ms；`ocean_reader`读取7个安全视图与函数成功，读取`users`/`worker_jobs`均为42501。API半径响应携带`spatial_filter`球面口径。
- 完成：新增结构化证据`docs/evidence/forecast-grid-eval.json`、`spatial-haversine.json`、`climatology-mhw.json`；README、TASKS、PROGRESS、verification与traceability同步阶段4–6事实。
- 验证（命令 / 结果）：后端`pytest -q` 184 passed；前端`npm.cmd test -- --run` 53 passed；Ruff、Alembic check、TypeScript、Vite生产构建、Prettier全部通过；Docker web已重建，database/backend/worker/web四服务healthy。
- 验证（迁移）：在专用`ocean_sentinel_test`重跑`g4d5e6f7a8b9 → f3c4d5e6a7b8 → e2b3c4d5f6a7 → f3c4d5e6a7b8 → g4d5e6f7a8b9`，upgrade/downgrade成功，`alembic check`无漂移。
- 问题：没有取得真实30年逐日气候态文件，标准热浪导入/检出仍只有合成测试，不得宣称真实热浪结果。Playwright仍未安装，未新增真实浏览器七页回归。空间耗时不含HTTP/并发；7样本P95仅作有限统计。
- 问题：阶段1的保底Tag、报告个人信息、8–10分钟录像和真实浏览器烟雾仍未完成；本轮未获用户确认，未commit、push或Tag。
- 下一步：用户确认后提交并冻结答辩版本，补最终录像/个人信息；如提供合格气候态文件，再执行真实标准热浪验收。

## 2026-12-06 阶段 3 增量更新收口

- 完成：ADR 008 冻结水位、单日完整性、preliminary/final、官方 NOAA HTTPS 白名单与失败不推进语义；新增 `ingestion_watermarks`、`import_runs.data_maturity` 和 `incremental_sync` worker 任务。
- 完成：逐日增量同步、缺口探测、重复任务复用、final SHA 修订审计、单日复核与数据管理页水位面板已接入；所有运行仍由独立 worker 在数据库租约下执行。
- 完成：Docker 真实样本将水位从 2025-12-31 推进到 2026-01-07，七日均覆盖 173 个活动分析网格；run 4 / job 7 新增 1,211 条、跳过 679 条，耗时 10.253831 秒，attempt=1。
- 完成：重复同步返回 HTTP 200 / `up_to_date`；run 5 / job 8 单日复核新增 0 条，水位保持 2026-01-07。当前观测 190,819 行、1,103 天，SST 总和 5,044,025.3987。
- 完成：气候态校验器覆盖 63,318 行整文件形状、SHA、173 点、366 天、p90 与 30 年基线判定；只使用显式合成 CSV 验证，未宣称真实气候态文件已入库。
- 完成：在 `ocean_sentinel_test` 实测 `c0a1b2c3d4e5 → a8d4c2e6f1b3 → c0a1b2c3d4e5` 往返，修复 B9 在命名约定下找错 CHECK 约束名的问题；`alembic check` 无漂移。
- 完成：新增增量与租约回归：ERDDAP 范围外占位行仍进入 PSL 官方镜像、跨日批次修订前 SHA、复核不跳过中间日期、完整导入初始化空水位、未应用 SHA 不冒充已应用、preliminary→final 元数据升级、过期租约拒绝终态、导入与增量任务互斥。
- 完成：Windows 原生链路启动 14.129 秒，实测 2 个 Uvicorn API worker、1 个独立 worker、health 与增量状态接口；停止后 8000/5173 无监听，Docker 四服务随后恢复 healthy。
- 验证（命令 / 结果）：`pytest -q` 145 passed；`npm.cmd test -- --run` 28 passed；Ruff、Alembic check、TypeScript、Vite 生产构建通过；生产构建仍有 charts chunk 约 220.88 KiB gzip 的大小提示。
- 证据：`docs/evidence/incremental-sync.json`、`docs/evidence/container-e2e.json`、`docs/evidence/worker-fault-recovery.json`。
- 问题：初始探测到 339 个 2026 缺日，只请求并完成前 7 天，剩余 332 天仍未同步；没有可验证的 preliminary 官方入口，不伪造 maturity；真实 final 值修订未出现，修订路径仅由合成测试覆盖。
- 下一步：真实浏览器七页回归仍待 Playwright；用户确认后可冻结阶段 3 并开始阶段 4 全海域回测表与并行编排。

## 2026-12-06 阶段 2 收口

- 完成：补齐 worker 健康文件与 Compose healthcheck；四服务均可报告 healthy。
- 完成：真实 Docker 空卷启动 25.373 秒达到四服务健康，迁移到 `a8d4c2e6f1b3`，管理员登录成功。
- 完成：容器中通过 worker 导入 2023–2025 NOAA 数据，得到 189,608 行、1,096 天、173 网格，SST 总和 5,014,662.7687；示范格心三步预测聚合 MAE 0.308043°C，持续基线 0.351250°C。
- 完成：预测运行中重启 backend 容器，API 8.13 秒恢复健康，任务 attempt=1 完成；完成 API 安全守卫和只读角色的 42501/25006/57014 探针。
- 完成：容器内 pg_dump 恢复后行数、日期、SST 总和与迁移版本一致，临时库已删除。
- 完成：收缩旧路径，删除 `83627113`、`83627112` 运行时依赖、启动恢复与 `BackgroundTasks`；Windows/Docker 均固定 2 个 API worker + 1 个 worker。
- 验证（命令 / 结果）：`pytest -q` 114 passed；`vitest run` 27 passed；Ruff、Alembic check、TypeScript、Vite build、Compose config 通过；Windows 原生启动 13.88 秒且旧 advisory lock 为 0，停止后 8000/5173 无监听。
- 证据：`docs/evidence/container-e2e.json`、`docs/evidence/worker-jobs.json`、`docs/evidence/worker-fault-recovery.json`。
- 问题：Playwright 仍未安装，浏览器七页回归尚未执行；DeepSeek 真实调用未在本轮重复。
- 下一步：执行阶段 3 增量水位与 2026 缺失日探测，或按用户确认范围开始阶段 4 全海域回测表与并行编排。

## 2026-12-06

- 完成：修复三年导入窗口与 API 731 天限制冲突；新增 1096 天回归用例；预测真实 HTTP 失败时隐藏旧成功结果并补测试；烟雾脚本切换到新版预测页选择器并支持环境变量覆盖演示指标；新增阶段 1 任务清单。
- 完成：按阶段 2 冻结要求修订 Q-06，新增 ADR 007，明确数据库租约任务、多实例 API 与不引入 Redis/MQ 的渐进迁移边界。
- 完成：新增 `worker_jobs` / `worker_job_items` expand 迁移与可空 `job_id`；实现任务状态机、租约心跳、有限重试、独立 worker；`USE_WORKER_JOBS=true`时启用 2 个 API worker 并将导入/预测切换到持久任务路径。
- 完成：Compose 增加 backend/web healthcheck 与 worker 服务；Windows 启动/停止脚本支持 worker 模式并按进程树清理；前端显示任务编号、尝试次数和心跳。
- 验证（命令 / 结果）：`pytest -q` 116 passed；`npm.cmd test` 27 passed；`ruff check app tests` 通过；`alembic check` 无漂移；TypeScript 与生产构建通过；`docker compose config` 通过；Alembic expand 迁移在测试库 downgrade/upgrade 往返成功。
- 验证（真实运行）：Windows 原生2个API worker + 1个独立worker启动成功；真实1日预测任务由worker首次抢占完成，耗时24.834秒，`selected_mae=0.144945°C`，证据见`docs/evidence/worker-jobs.json`；worker模式启动/停止后无监听或项目进程残留。
- 问题：本机 Playwright 未安装，浏览器烟雾脚本未执行；Docker 端到端仍未验证。
- 问题：真实 worker 强杀接管和 API 重启故障注入尚未执行。
- 决策：阶段2采用开关双跑，`USE_WORKER_JOBS=false`保持v1.0回退路径；收缩期再删除旧的单实例锁与`BackgroundTasks`分支。
- 下一步：执行真实故障注入与Docker端到端；用户确认后提交并打答辩保底 Tag；复跑浏览器烟雾；补全报告个人信息与录像。
