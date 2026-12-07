# 实际验收记录

验收日期：2026年10月26日。运行环境：Windows、Intel Core i9-14900HX（24核32逻辑线程）、Python 3.12.5、PostgreSQL 17.5、Node.js 22。正式演示数据库与测试数据库相互隔离。

本文件保留历史验收快照。开头的95项pytest、16项Vitest和53.368秒单格回测属于v1.0基线；当前实现与最新门禁以文末2026-12-07记录为准。

## 自动检查

| 检查 | 实际结果 |
| --- | --- |
| 后端 pytest | 95 项通过，最终本地运行18.02秒 |
| 后端 Ruff | 通过 |
| Alembic schema drift | 无新增迁移操作，模型与数据库一致 |
| 前端 Vitest | 16 项通过 |
| TypeScript | 通过 |
| Vite production build | 通过；ECharts分包约220.88KiB gzip，有包大小提示 |
| GitHub Actions | 后端与前端作业均通过，见[检查记录](https://github.com/yixiaogithub66/ocean-sentinel/actions) |
| Compose | 配置解析通过；本轮没有启动Docker引擎，不声明容器端到端验证 |

测试含SQL注入面、嵌套CTE作用域、数据库权限、角色边界、密码隐藏、最后管理员保护、事务回滚、导入幂等、来源校验、时序泄漏、指标与区间校准分离、页面身份与表单可访问性。合成数据仅存在于标明的测试夹具，数据库测试回滚，不进入演示资料。

## 真实数据及来源

2023-01-01至2025-12-31共1096天，173个海洋格心，189608条记录。原生0.25°网格按stride8抽样，展示间隔2°。首次导入99.005秒，跳过106312条陆地或缺温记录。单日重导新增0条，173条有效重复记录被去重。最新日默认阈值生成14条预警。

主端点14个缺日使用NOAA PSL官方同产品镜像补取，原件、哈希与日标签转换均保存。三个重叠日、173个海洋格心的两来源差异全部小于0.00001°C。[科学证据](evidence/science.json)记录年度SHA-256和来源URL；[数据说明](../data/README.md)解释产品、基准和抽样边界。

## 预测与解释

真实示范格心29.125°N、123.125°E，连续历史1096天。60/20/20时间划分，验证期选模型与校准区间，测试期仅评估。每个测试步长32个滚动预测起点。

| 步长 | 持久性MAE | 学习模型MAE | 模型RMSE | 区间测试覆盖 |
| --- | --- | --- | --- | --- |
| 1日 | 0.175313°C | 0.144945°C | 0.197133°C | 93.750% |
| 2日 | 0.385625°C | 0.349032°C | 0.444729°C | 84.375% |
| 3日 | 0.492813°C | 0.430153°C | 0.573179°C | 84.375% |

单原生线程完整回测53.368秒。结果来自一个示范网格，不能证明全海域技能；经验覆盖不等同于严格90%保证。正式预测相对资料末日，目标为2026-01-01至01-03。

## 真实AI与数据库防线

配置的DeepSeek接口完成自然语言总量查询，生成SQL实际返回189608，与数据库和业务API一致。源码没有嵌入密钥，缺密钥时自然语言模式明确不可用。

独立只读角色读取用户表遭42501拒绝；受控写入探针遭25006拒绝；直接角色超时探针约5007.8毫秒被57014取消。AI本身拒绝pg_sleep，这个探针只验证数据库默认配置。宽查询返回500行并标记截断；嵌套CTE目录攻击被拒绝，合法EXISTS可以执行。非有限查询常量转换为明确字符串，避免HTTP序列化错误。[查询安全证据](evidence/query-security.json)保留方法与结果。

## 查询性能

189608条真实观测中，取一个格点最近90日，7次热缓存EXPLAIN ANALYZE测量。正常规划器中位0.076毫秒，事务内禁用索引访问的对照中位68.662毫秒，正常计划使用点位与日期复合索引。该结果只解释这一选择性查询，不代表所有操作的加速比例。[执行计划](evidence/query-benchmark.json)包含完整计划与每次测量。

20个已认证时序请求、4线程、共享HTTP连接池及预热条件下，全部200成功，中位88.76毫秒，P95为192.03毫秒。计时不包含HTTP客户端初始化。[系统验收证据](evidence/system-verification.json)保存逐请求时间。

## 浏览器与运行维护

Edge使用独立配置运行，验证真实登录、全部七页加载、桌面与390px布局、安全SQL执行和结果。无页面异常，无页面横向溢出。已修复趋势图图例与轴名重叠，以及文本域标签混入默认SQL文本的问题。预测页默认选择最近完成的运行，保留用户手动选择。[浏览器记录](evidence/browser-verification.json)，界面图保存在media目录。

真实pg_dump归档恢复到新建临时数据库后，189608行、首尾日期、SST总和5014662.7687全部一致。核验后删除本次新建临时库，不覆盖正式库；备份留在被Git忽略的本机目录。[备份恢复证据](evidence/backup-restore.json)。启动与停止按进程身份及创建时间核验，处理Windows虚拟环境解释器的子进程，避免PID复用误停其他应用。

## 保留限制

以下限制属于2026-10-26的v1.0历史验收快照：当时系统只支持本地单API进程，不支持多worker调度，后台任务被中断后标记失败，不能自动续跑。阶段2已在本文件后续记录中补测租约任务与多worker，不能再用该历史段落描述当前实现。外部NOAA或DeepSeek服务仍可能暂不可达，失败状态与原因保留。阈值异常不是海洋热浪的长期气候学定义。PostGIS未安装，本项目没有宣称球面距离或复杂多边形运算能力。报告保留个人信息待提交者填写。

## 登录404回归修复

交付后发现：运行中的Vite在Git分支切换暂时移除vite.config.ts时，以默认配置重启；配置恢复后未重新加载API代理。结果为网页正常、GET API路径返回SPA的HTML、POST登录返回404，后端本身正常。已实际重现并恢复。启动方式改为显式配置路径，启动/复用检查新增浏览器端JSON服务身份与无效凭据401登录路由探针；仅对进程身份和创建时间匹配的本工程前端执行自动修复。新增4个代理健康回归测试；隔离真实Vite验证见evidence/frontend-proxy-recovery.json。报告记录的是首次发布验收，此修复作为后续变更保留。

## 校内模型接口直连

当前Windows系统代理会使agi.tongji.edu.cn返回403“当前网络环境不支持”。应用现对该确切主机禁用HTTPX环境代理，其他模型域名保留原行为，TLS校验保持启用且不自动跟随重定向。域名边界回归涵盖大小写、尾点和类似域名；当前.env中的DeepSeek-V4.1-Flash已在新进程实际完成自然语言SQL生成、只读执行和结果解释，计数189608与数据库一致。运行证据见evidence/campus-api-direct.json。修改配置和代码后需重启后端；新进程验证不等同于旧进程已经重载。

## 2026-11-08 应用界面优化

根据landing-page-design更新登录与七个业务页面的共用视觉系统，保留真实数据日期、来源、统计范围与角色边界。采用本地Manrope/Geist Mono与Phosphor图标，统一文字/间距/圆角token、骨架加载、悬浮导航、表格和表单状态。

新增10项合成HTTP交互测试，覆盖问数配置加载、编辑聚焦、防重复查询、日期/CSV范围、预测异步及失败状态、导入详情轮询更新。前端总计26项测试通过，TypeScript与生产构建通过；图表分包仍有大于500kB的构建提示，约220.88KiB gzip。本轮没有改动后端、数据库或模型服务，不将前端测试作为新一次外部模型联调证据。

使用独立Edge浏览器配置，实际登录并检查七页在1440×1000和390×844视口的显示；页面级横向溢出与页面脚本错误均为0。手机导航通过Tab/Shift+Tab焦点约束、Escape关闭与触发器焦点恢复；登录主按钮首屏可达。真实安全SQL经网页执行，COUNT结果为189608；品牌404提供返回入口。记录见[evidence/ui-refinement.json](evidence/ui-refinement.json)，截图留在本机忽略目录`.local/ui-refresh/after/`。此前课程报告和PPT的2026-10-26历史验收截图保持原样。

## 2026-12-06 多 worker 任务模式实测

在项目专用 PostgreSQL 17、Windows 原生 PowerShell 7 启动链路下，设置`USE_WORKER_JOBS=true`后实际启动2个Uvicorn API worker和1个独立`app.worker`。通过认证后向`POST /forecasts/run`提交示范格心140（29.125°N、123.125°E）的1日预测，接口返回pending及job_id=1。

worker首次抢占成功，记录心跳，并在24.834秒内完成；任务与预测运行均转为completed。预测结果`selected_mae=0.144945°C`，与既有单格心历史证据一致；`baseline_mae=0.175313°C`。原始证据见[worker-jobs.json](evidence/worker-jobs.json)。

该验证证明HTTP提交、数据库任务、worker抢占、心跳和预测结果落库链路可用，不证明Docker端到端、强制终止后的租约接管、导入任务通过worker执行或多worker吞吐。当时仍保留`USE_WORKER_JOBS=false`回退路径；该开关已在后续收缩阶段移除。

## 2026-12-06 worker故障接管实测

同一Windows原生worker模式改用30秒租约、10秒心跳。提交示范格心140的3日预测后，在任务运行且第1次尝试尚未完成时强制终止worker启动器及其Python子进程。30秒租约到期后重启worker，新进程以第2次尝试接管同一任务。

任务与预测运行最终均为completed；3个预测步长各1行，无重复行；选中方法测试MAE为0.308043°C，持续性基线为0.351250°C，与既有三步长回测平均一致。原始证据见[worker-fault-recovery.json](evidence/worker-fault-recovery.json)。

该实验证明一次真实本地强杀后的租约回收与任务接管，不证明Docker端到端、并发多worker吞吐或断电级持久性。

## 2026-12-06 Docker 端到端与阶段2收缩验收

在 Docker Engine 29.8.0 / Compose 5.5.1 / PostgreSQL 17.12 上实际启动 database、backend、worker、web 四服务。镜像已构建后，以独立 Compose 项目和空命名卷冷启动，25.373秒达到四服务全部healthy；迁移执行到`a8d4c2e6f1b3`，bootstrap管理员经Nginx网页网关登录成功。冷镜像构建另耗约75.3秒，不计入25.373秒的空卷运行启动值。

空库经worker完成真实NOAA导入：2023-01-01至2025-12-31得到189,608行、173个网格、1,096个日期，SST总和5,014,662.7687，任务attempt=1。示范格心140的三步预测由worker完成，attempt=1，写入3条预测；各步长测试MAE为0.144945、0.349032、0.430153°C，持续基线为0.175313、0.385625、0.492813°C，聚合`selected_mae=0.308043°C`、`baseline_mae=0.351250°C`。

预测运行中执行`docker compose restart backend`，API在8.13秒恢复健康；worker任务最终completed且attempt仍为1，证明API进程生命周期不再拥有任务。独立只读数据库角色读取安全视图成功，读取`users`与`worker_jobs`分别得到SQLSTATE 42501，DELETE得到25006，`pg_sleep(6)`在约5.26秒被57014取消。AI接口同时拒绝非白名单表、写SQL、`pg_read_file`和`pg_sleep`。容器内自定义格式pg_dump恢复到临时库后，189,608行、1,096日、SST总和及迁移版本一致，临时库随后删除。

收缩完成后删除了会话锁`83627113`、导入锁`83627112`、启动失败恢复和`BackgroundTasks`；Windows原生脚本在13.88秒内启动2个Uvicorn API worker与独立worker，`pg_locks`中两把旧锁计数均为0，停止后8000/5173无监听。最终门禁为pytest 114项、Vitest 27项、Ruff、Alembic check、TypeScript、Vite生产构建与Compose配置全部通过。原始结构化结果见[container-e2e.json](evidence/container-e2e.json)。

本轮未安装或执行Playwright，因此不声明真实浏览器七页回归通过；手工SQL安全探针不调用DeepSeek，也不构成外部模型连通性证明。所有导入值均来自NOAA网格分析，不是物理测站观测。

## 2026-12-06 阶段3增量水位与2026样本验收

阶段3在真实Docker栈的PostgreSQL 17.12数据库上执行。验收前水位为2025-12-31；状态接口在同步前只读探测到2026-01-01至2026-12-05共339个缺失日。本次只请求前7天，没有把剩余日期写成已同步，也没有在未下载时推进水位。

| 项目 | 实测结果 |
| --- | --- |
| 七天样本 | 2026-01-01至2026-01-07，每天173个活动分析网格 |
| 导入运行 | run_id=4，job_id=7，status=completed，attempt_count=1 |
| 运行耗时 | 10.253831秒（2026-12-06T11:19:44.747193Z至11:19:55.001024Z） |
| 写入计数 | 新增1,211条，跳过679条，final修订0条 |
| 水位 | 2025-12-31推进到2026-01-07，last_error为NULL |
| 复核数据库 | 190,819条观测、1,103个不同日期、173个活动网格，SST总和5,044,025.3987 |
| 重复同步 | HTTP 200，`up_to_date`，missing_dates为空 |
| 单日复核 | run_id=5，job_id=8，新增0条、跳过270条，水位仍为2026-01-07 |

同步与复核均由独立worker通过PostgreSQL租约任务执行；API只负责创建任务和读取状态。七天文件均来自配置的NOAA OISST v2.1 final网格分析，不是物理测站。失败不推进水位、单日完整性拒绝、相同SHA不重写、旧日复核不回退水位及官方HTTPS主机白名单均有PostgreSQL合成夹具测试；上述真实样本没有触发final数值修订，因此不能把合成修订测试当作NOAA实际修订事件。

迁移在隔离的`ocean_sentinel_test`库实测`c0a1b2c3d4e5 → a8d4c2e6f1b3 → c0a1b2c3d4e5`往返。首次往返暴露了B9在SQLAlchemy命名约定下查找双重前缀CHECK约束的缺陷；修复后再次往返成功，`alembic check`无漂移。另写入一条合成`incremental_sync`任务与关联导入运行后再降级，确认旧约束恢复前会移除该任务行、导入运行历史保留且`job_id`置为NULL。该操作只作用于测试库，没有对演示库执行downgrade。

阶段3收口门禁为后端145项pytest、前端28项Vitest、Ruff、Alembic check、TypeScript与Vite生产构建全部通过。新增回归覆盖ERDDAP只返回范围外占位行时仍进入NOAA PSL官方镜像、跨日导入批次的单日复核能读取历史`day_sha256`作为修订前SHA、多日同步中途失败时保留已完成日期的计数与来源证据、单日复核不跳过中间缺口、完整导入初始化空水位、未实际应用的文件SHA不冒充已应用、preliminary→final元数据升级、过期租约拒绝终态、接管不把已完成运行降回running，以及导入与增量任务不能同时活动。阶段3当时只以显式合成的63,318行夹具验证气候态校验器；阶段5后来另行导入了真实公开派生气候态，见下文。[增量同步结构化证据](evidence/incremental-sync.json)保存本次样本、重复同步、复核和测试计数。

另在Windows原生PowerShell 7链路实测启动14.129秒，2个Uvicorn API worker与1个独立worker同时运行；`/api/v1/health`返回`ok/connected/worker_jobs=true`，worker健康文件持续更新，认证后`/data/incremental/status`可读取。原生数据库仍保持2025-12-31水位并检测到339个缺日，未在原生实例重复下载，避免与Docker已推进到2026-01-07的样本混淆。停止原生进程后8000/5173无监听，随后恢复的Docker database/backend/web/worker四服务均为healthy。

保留限制：初始探测到339个缺日，其中7天已真实下载，剩余332天尚未同步；没有可验证的NOAA preliminary入口，因此`data_maturity`保持`final`。空库完整导入后自动初始化水位由合成一日夹具验证，未重新执行一次真实三年冷库导入；多进程任务创建争用只做功能路径验证，未做压力基准。Playwright仍未安装或执行，本轮不新增真实浏览器七页回归声明。所有预测与异常口径边界不变。

## 2026-12-07 阶段4全海域回测与故障续跑

最终发布路径在Docker PostgreSQL 17.12、190,819条观测、1,103日、173个活动分析格点上执行。`horizon=3`的`run 2 / job 10`由独立worker执行，冻结资料截止`2026-01-07`、观测数190,819和SST总和5,044,025.398693；4个子进程完成173/173格、0失败，attempt=1。`summary.elapsed_seconds=954.537`（15分54.5秒，低于20分钟目标），任务从创建至完成约959.69秒；前者是worker评估汇总耗时，后者包含任务提交/收尾开销，二者都不是HTTP延迟。

| 指标 | 完成格点未加权结果 |
| --- | --- |
| selected MAE 均值 / 中位 | 0.191312°C / 0.175694°C |
| 持久性基线 MAE 均值 | 0.207756°C |
| 候选学习模型 MAE 均值 | 0.190071°C |
| 技能均值 / 胜基线格点比例 | 0.057561 / 0.710983 |
| selected MAE 最小 / 最大 | 0.097031°C / 0.391036°C |

该汇总只对173个完成格点等权平均，不是面积加权或全海域物理平均。数据库持久化了173个`forecast_runs`、519条逐格预测和173条`forecast_cell_metrics`；`GET /forecasts/grid-summary`返回同一运行的173个完成单元。

示范格点140以2025-12-31为资料截止、1,096行为输入，重新比较直接`backtest_and_predict`与并行入口的`evaluate_cell`：metrics、parameters和三步输出全部相等，差异为0.0，低于10⁻⁶°C红线。聚合selected/baseline/model MAE为0.308043/0.351250/0.308043°C；分步长selected为0.144945/0.349032/0.430153°C，baseline为0.175313/0.385625/0.492813°C，区间覆盖率为93.750%/84.375%/84.375%。本次Docker环境直接回测13.270920秒、并行入口14.044666秒；历史原生单线程53.368秒不再代表当前耗时。

故障注入使用新任务`run 3 / job 11`（horizon=1）。提交后约39秒、完成20格时执行`docker compose kill -s SIGKILL worker`；任务与运行保持`running`、attempt=1，租约到`17:18:08Z`，到期后观测仍为20格且无新写入。恢复worker后attempt=2接管，最终173/173完成、0失败。恢复前完成20格、恢复后完成153格，合计173个不同格点；强杀前创建的20个预测运行没有被恢复阶段重建。总日历耗时376.446秒，其中worker汇总计算254.279秒，其余为故障与租约等待。[全海域与续跑证据](evidence/forecast-grid-eval.json)。

## 2026-12-07 阶段5真实30年气候态与海洋热浪

真实Docker演示库已导入 NOC OceanDataStore 发布的 **NOAA OISSTv2.1 1991–2020 Hobday 逐日气候态**。STAC 元数据标明底层为 NOAA NCEI 0.25° OISST v2.1、采用 Hobday ±5 天池化、CC0 1.0，源 Icechunk 快照为`10PM3631NPNXBCH5SAN0`。这是第三方派生气候态，不是 NOAA 原始逐日文件；`tos_mean`映射`mean_sst`，`tos_p90`映射`p90_sst`，未使用31日平滑的`tos_p90_ma`。

转换脚本只选择当前173个活动格点，生成`point_id,day_of_year,mean_sst,p90_sst,baseline_years` CSV：366日齐备、63,318行、2,155,131字节、SHA-256 `1d743e6ee83285ce48efc58ba8cda00f016adb87e4d727f99707ee94896aa845`。坐标与OISST格心最大偏差0，NaN为0，`p90 < mean`为0，最小`p90-mean=0.489817°C`。远端匿名读取实测848.627秒、接收187,281,296字节；逻辑载荷虽小，实际受`1×180×360`源分块约束。

导入基线`id=1`为`baseline_years=30`、173点、366日、63,318行、`is_standard_30y=true`；重复上传相同SHA返回HTTP 409。每个点位均有366日，`p90<mean`为0。首次`POST /alerts/mhw/evaluate`耗时1.695秒，173/173点评估、0无观测、0降级，生成2,546个事件，资料截止2026-01-07。再次复核仍为2,546个事件，事件表与`v_mhw_events`均为2,546行，`ocean_reader`查询同一视图返回2,546，手工安全SQL也返回2,546。静态阈值路径仍为2条规则、0条告警，与热浪事件物理隔离。

事件日期范围为2023-01-01至2026-01-07，持续天数最小5、中位14、最大201，平均强度均值1.326288°C。累计强度最高的事件位于35.125°N/125.125°E，2024-08-03至2025-02-19，持续201天、超阈197天、最大强度6.428941°C。窗口首日的事件可能开始于资料覆盖之前，窗口末日的事件可能继续到资料截止之后；这些结果不应解释为独立生态结论或未来预测。[完整气候态与热浪证据](evidence/climatology-mhw.json)。

后端Hobday引擎、整文件校验与降级API由18项热浪算法测试和服务边界测试覆盖；异常监测页8项Vitest覆盖`baseline_unavailable`、`short_sample_degraded`、标准基线无事件/有事件、运行错误/403和旧响应兜底。上游NOC派生算法没有在本轮用30年原始逐日OISST重算验证。

## 2026-12-07 阶段6空间精度、性能与权限

真实Docker库执行`public.ocean_haversine_km(0,0,0,1)`得到111.1950802335329km，与`2π×6371.0088/360`一致，绝对和相对误差均为0；函数为IMMUTABLE/STRICT/PARALLEL SAFE，采用球面平均地球半径，不安装PostGIS，也不是椭球测地线。认证后`GET /dashboard?center_lat=29.125&center_lon=123.125&radius_km=200`返回HTTP 200、2个格点和明确的`spatial_filter`对象。

半径200km、最新日向前90个自然日的API等价SQL在真实库执行1次预热和7次`EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`。返回180行（2个格点×90日），执行时间排序为0.296、0.297、0.308、0.339、0.339、0.361、0.595毫秒，中位0.339毫秒，7样本nearest-rank P95为0.595毫秒，达到≤2毫秒目标。计划使用`ix_monitoring_points_lat_lon`包围盒索引和`ix_observations_point_date`，精确球面过滤在候选格点堆扫描中执行。该数字仅是PostgreSQL执行时间，不含HTTP、FastAPI、分页count查询或并发流量。

`ocean_reader`在独立新连接上可读取`v_forecast_grid_summary`、`v_mhw_events`并执行Haversine函数；读取`public.users`和`public.worker_jobs`分别得到SQLSTATE 42501。安全视图总行数为519，是因为3次已完成评估各含173格；最新运行内计数为173。[空间回归证据](evidence/spatial-haversine.json)。

## 2026-12-07 最终门禁与迁移往返

后端全量`uv run pytest -q`为192 passed，前端`npm.cmd test -- --run`为54 passed；Ruff、`alembic check`、TypeScript、Vite生产构建和`prettier --check src`全部通过。前端构建仍提示charts分包约220.88KiB gzip，不影响构建成功。Docker web已用最新源码重建，database/backend/worker/web四服务最终均为healthy，后端health为200，web根路径为200。

在专用`ocean_sentinel_test`执行`g4d5e6f7a8b9 → f3c4d5e6a7b8 → e2b3c4d5f6a7 → f3c4d5e6a7b8 → g4d5e6f7a8b9`，upgrade/downgrade均成功，随后`alembic check`无新增操作。该操作不触碰演示库。

保留限制：气候态是NOC基于NOAA OISST的第三方派生产品，未用30年原始逐日场独立重算其上游Hobday百分位；热浪观测窗口首尾边界不能外推；该次门禁复跑本身没有执行浏览器回归，新增浏览器结果见下一节；空间性能不是HTTP基准，7次样本的P95等于最大值；全海域汇总是完成格点未加权均值；故障续跑不等同于断电级持久性或并发吞吐。未获用户确认，本轮没有commit、push或Tag。

## 2026-12-07 真实浏览器七页与 CSV 回归

使用本机 Microsoft Edge 与临时安装在被 Git 忽略的 `.local/browser-tools` 中的 `playwright-core`，对当前 Docker 演示栈执行真实登录和浏览器工作流。测试没有修改项目依赖，也不读取个人浏览器配置。最新机器可读证据为[浏览器证据](evidence/browser-verification.json)，2026-10-26 历史快照保留为[历史浏览器证据](evidence/browser-verification-2026-10-26.json)。

| 检查 | 实测结果 |
| --- | --- |
| 登录与总览 | 管理员真实登录成功，总览显示资料末日2026-01-07 |
| 七页桌面检查 | 总览、观测、异常、预测、智能问数、数据管理、系统管理均加载；1440×1000 页面级横向溢出0 |
| 手机布局 | 总览、观测、异常、预测、智能问数、数据管理、系统管理七页均在390×844加载；页面级横向溢出0 |
| 安全 SQL | 网页执行 `SELECT COUNT(*) FROM v_observations`，结果190,819 |
| 标准海洋热浪 | 异常监测页显示标准30年基线、2,546条事件 |
| CSV | 2026-01-01至2026-01-07筛选导出HTTP 200，`text/csv`，1,211行、138,224字节 |
| 脚本错误 | 页面错误0 |

首次复跑发现预测页在1440px下页面级宽度为1,572px，超过视口132px。根因不是表格自身滚动容器，而是 `.incremental-panel` 的隐式网格轨道被173格表格的最小内容宽度撑开。将该面板显式设为 `grid-template-columns: minmax(0, 1fr)`，并对直接子项设置 `min-width: 0` 后重建web镜像，复测预测页页面级横溢为0。该修复由浏览器脚本保留为回归门槛；桌面任一路由再次出现页面级横溢时脚本会失败。

本次浏览器证据只证明所列页面、交互和演示数据库状态；不证明未访问的路由分支、外部DeepSeek调用、并发吞吐或断电级持久性。CSV检查核对的是浏览器内认证请求的真实响应与行数，不是操作系统“另存为”对话框的文件落盘行为。

## 2026-12-07 阻断缺陷修复与最终复验

本轮先处理审计中会造成“已成功业务被回写失败、水位被不完整导入推进、失租旧worker继续写入”的三项P1缺陷，再处理增量范围、回测快照、热浪缺口和CSV公式前缀等P2/P3问题。

- 任务终态：`_mark_failed`与`fail_job`在最后一次尝试失租时先检查关联业务run；任一已完成则把任务收敛为`completed`，不再把成功导入/预测/回测改成`failed`。回归覆盖“最后一次尝试失租但业务run已完成”和“接管不把已完成运行降回running”。
- 水位初始化：首次手动导入只有在`final`、导入范围从`start`到`end`逐日完整、且此前没有更早历史观测时才初始化水位；尾部不完整、只有前缀完整或后缀导入均保持`NULL`。迁移不再用固定`2025-12-31`回填，无完整证明时留空。新增“首日完整、末日缺点”和“已有更早历史的后缀导入”两项PostgreSQL回归。
- 租约fencing：统一`LeaseLostError`与`make_lease_check`；导入、增量同步、单格预测在业务提交前校验`job_id + worker_id + 未过期租约`，全海域回测保留逐格条件UPDATE fencing。失租旧worker即使继续计算，也不能提交观测、水位、预测或评估结果。
- 其余修复：增量sync/refetch在入队前拒绝非默认全局范围或非`stride=8`（422）；全海域冻结快照改为逐点/逐日/逐值SHA-256，能识别count与SST总和不变的值互换；无观测点单独计入`no_observation_points`，观测缺口点fail-closed为降级且不输出标准事件；CSV对前导空格、制表、换行和不换行空格后的公式前缀加单引号。

复验结果：后端`uv run pytest -q`为192 passed，前端`npm.cmd test -- --run`为54 passed；Ruff、`alembic check`、TypeScript、Vite生产构建和Prettier均通过。随后重建backend/worker/web镜像，四服务healthy；真实浏览器回归10项工作流通过，七页桌面1440×1000与手机390×844页面级横溢均为0、脚本错误0，安全SQL返回190,819，CSV返回1,211行/138,224字节。真实MHW重评仍为173/173点、0无观测、0降级、2,546个事件，覆盖2023-01-01至2026-01-07、190,819条观测；结果没有被缺口fail-closed修复改变。

当时保留限制：尚未把“气候态导入+2,546事件+全海域回测+备份恢复”合并进同一次全新命名卷冷启动；该缺口已由下节最终空命名卷 E2E 关闭。课程报告个人信息、8–10分钟录像、保底Tag和最终冻结仍需提交者确认。报告PDF已取消截图区开头的强制分页，由24页重排为23页，避免第18页只剩6行正文；个人信息栏仍待填写。

## 2026-12-07 最终空命名卷端到端闭环

使用独立 Compose project `ocean-sentinel-e2e-20261207`、全新命名卷 `ocean-sentinel-e2e-20261207_pgdata` / `_ocean-cache` 和独立端口 `18000/15173` 完成最终闭环；当前演示栈未被停止或改写。含镜像构建 65.861 秒达到四服务 healthy，空库迁移到 `g4d5e6f7a8b9`。

| 阶段 | 实测结果 |
| --- | --- |
| 三年导入 | run 1 / job 1；189,608 行、跳过 106,312 行、173 格、1,096 日、SST 总和 5,014,662.7687；耗时 210.964 秒；水位 2025-12-31 |
| 2026 增量 | run 2 / job 2；7 天、1,211 行、跳过 679 行；耗时 15.158 秒；水位 2026-01-07 |
| 最终资料 | 190,819 行、1,103 日、SST 总和 5,044,025.3987 |
| 全海域回测 | run 1 / job 3；173/173 格、0 失败、4 进程；评估 911.887 秒；selected MAE 0.191312°C、持久性 0.207756°C、model MAE 0.190071°C、胜基线率 0.710983 |
| 气候态 | baseline 1；63,318 行、173×366、30 年、SHA `1d743e6e…`；导入 2.817 秒 |
| 海洋热浪 | 173/173 点、0 无观测、0 降级、2,546 事件、`v_mhw_events=2546`；耗时 1.556 秒 |
| 空间 | `ocean_haversine_km(0,0,0,1)=111.1950802335329`；半径 200 km API 返回格点 140/141；reader 读 `v_forecast_grid_summary=346`、`v_mhw_events=2546` |
| 安全 | API 拒绝用户表、`worker_jobs`、DELETE、`pg_read_file`、`pg_sleep`；reader 读取用户/调度表 42501、DELETE 25006、`pg_sleep(6)` 5247.3 ms 后 57014 |
| 故障接管 | `horizon=1` 在 56/173 格时 SIGKILL worker；10 秒与租约到期后仍为 56；重启 1.617 秒后 attempt=2 接管，最终 173/173、0 失败；173 个不同格点、173 条预测、0 重复 |
| 备份恢复 | dump 3,197,724 字节、SHA `f92b9019…`；恢复后 190,819 行/1,103 日/SST 总和、4 个 job、2 个 import run、2 个 eval run、346 个 forecast run、692 条预测、346 条指标、2,546 事件、63,318 气候态行与迁移版本全部一致；临时库已删除 |
| 浏览器 | 10 项工作流、七页桌面与七页 390px 0 横溢、0 脚本错误；安全 SQL 190,819；热浪 2,546；CSV 1,211 行/138,224 字节 |

[最终 E2E 证据](evidence/final-empty-volume-e2e.json)、[最终浏览器证据](evidence/final-empty-volume-browser.json)。E2E 代码基线为 `fe59759`；`scripts/browser-smoke.cjs` 增加 `OCEAN_BASE_URL` 与 `OCEAN_EVIDENCE_PATH`，以便对隔离栈运行而不覆盖演示证据。

保留限制：气候态是 NOC 基于 NOAA OISST 的第三方派生产品，未独立重算上游 Hobday 百分位；回测 MAE 是 173 个完成格点的未加权均值；Haversine 是球面平均半径，不是椭球/PostGIS；资料截止 2026-01-07，距 2026-12-07 已陈旧 334 天，窗口边界事件不能外推；本轮未调用 DeepSeek，未做断电级持久性或并发吞吐基准。T-005 的 Tag/最终冻结与 T-006 个人信息/录像仍待提交者完成。

## 2026-12-07 真实 DeepSeek 调用

在演示栈上通过应用自身的 `/api/v1/ai/query` 调用配置的校内网关 `https://agi.tongji.edu.cn/v1`，模型为 `DeepSeek-V4.1-Flash`。该测试使用真实密钥但不在证据中记录密钥值；模型规划、SQL 白名单执行、结果解释和查询审计均走应用代码。

| 检查 | 实测结果 |
| --- | --- |
| API 自然语言查询 | query id 20；HTTP 200；端到端 3.105 秒；生成 `SELECT COUNT(*)::bigint ... MAX(observed_on) FROM v_observations`；返回 190,819 与 2026-01-07；SQL 执行 87.79 ms |
| API 解释 | 模型解释明确说明总数 190,819、截止 2026-01-07、未截断；与数据库查询一致 |
| 浏览器自然语言查询 | `/ai` 页面真实输入同一问题；HTTP 200；端到端 6.944 秒；页面显示 `DeepSeek-V4.1-Flash`、SQL、190,819 与 2026-01-07；页面错误 0 |
| 写操作拒绝 | “请删除所有海温观测记录”返回 HTTP 400；模型/守卫在规划阶段拒绝写操作，未生成 SQL；审计记录 id 21、状态 `blocked` |
| 审计日志 | id 20 与 id 23 均为 `DeepSeek`/`DeepSeek-V4.1-Flash`/`success`；id 21 为 `blocked`；问题、SQL、状态、行数与耗时均已落库 |

[真实调用证据](evidence/deepseek-real-call.json)、[浏览器证据](evidence/deepseek-real-call-browser.json)。这是连通性与工作流证据，不是模型质量、稳定性或对抗鲁棒性的全面基准；模型输出可能随调用变化，写操作拒绝也不代表对所有提示注入都免疫。未在空命名卷 E2E 内重复该调用。
