# 海温智测 · Ocean Sentinel

基于 Python、PostgreSQL 与 DeepSeek 的海洋表面温度监测、异常分析、可验证预测和自然语言 SQL 系统。

一个可在 Windows 本地运行的完整数据库课程项目：真实 NOAA 数据导入、地理与时间序列分析、阈值预警、具有时间回测证据的短期预测，以及经过数据库权限与语法树双重约束的自然语言 SQL。

## 快速开始

前置条件：Python 3.12、uv、Node.js 22、PostgreSQL 17 的命令行工具在 PATH 中。本机脚本创建项目专用的 `.local/postgres`，监听 `127.0.0.1:55432`，不修改系统 PostgreSQL 服务。

```powershell
git clone https://github.com/yixiaogithub66/ocean-sentinel.git
cd ocean-sentinel
./scripts/setup-local.ps1
# 在自动生成的 .env 中填写 DEEPSEEK_API_KEY
./scripts/start-local.ps1
```

浏览器打开 **http://127.0.0.1:5173**，API文档为 **http://127.0.0.1:8000/docs**。初始账号 `admin`，随机密码位于本机 `.env` 的 `BOOTSTRAP_ADMIN_PASSWORD`。管理员可在系统管理中创建分析者和查看者。不要把 `.env` 或数据库备份提交到仓库。

使用同济校内接口时，将 `.env` 的 `DEEPSEEK_BASE_URL` 设为平台提供的地址（例如 `https://agi.tongji.edu.cn/v1`），模型名使用平台提供的值。应用对 `agi.tongji.edu.cn` 使用直连，其他模型域名仍遵循系统代理。修改 `.env` 后须重启后端加载配置。

关闭应用：`./scripts/stop-local.ps1`；同时关闭项目数据库：`./scripts/stop-local.ps1 -IncludeDatabase`。启动脚本固定运行 2 个无状态 API worker 和 1 个独立任务 worker，长任务只通过 PostgreSQL 租约任务执行。

启动脚本会同时检查浏览器端的API转发与登录路由；如果本工程遗留的前端进程丢失代理，会自动重启恢复。单独诊断可运行 `./backend/.venv/Scripts/python.exe scripts/check_web_gateway.py`，不能只凭首页能打开判断系统可用。

### 持久任务执行

`start-local.ps1` 始终启动 2 个 Uvicorn API worker 和独立 `app.worker`。网页导入与预测只创建持久化的 `worker_jobs` 与业务 run，由 worker 通过 PostgreSQL `SKIP LOCKED` 抢占执行；`GET /api/v1/data/jobs/{id}` 可查看状态、尝试次数、心跳和租约。任务默认每 15 秒续租，60 秒未续租可由另一个 worker 接管，最多尝试 3 次。API 进程重启不拥有任务，也不会把运行中的任务标为失败。`stop-local.ps1` 会按进程身份停止全部本项目进程。

## 导入真实资料

新克隆仓库不携带大型原始资料。登录后在“数据管理”发起 NOAA 导入，推荐日期 `2023-01-01` 至 `2025-12-31`，边界 105–135°E / 5–40°N，stride=8。原始分辨率为0.25°，展示抽样间隔为2°。也可在 API 未运行时通过命令行导入：

```powershell
./backend/.venv/Scripts/python.exe scripts/import_noaa.py --start 2023-01-01 --end 2025-12-31
# 只下载缓存（不入库）：
cd backend
uv run python scripts/fetch_noaa.py --help
```

程序保留原始文件、URL、获取时间、SHA-256和导入批次。经核验的同范围年度缓存可按日切片复用，重复数据由业务唯一键去重。远程失败明确记录失败，不用模拟温度代替。数据源与镜像补日说明见 [data/README.md](data/README.md)。

当前已完成观测核验的 Docker 演示库包含 **190,819 条真实记录、173 个海洋网格、1,103 天**；其中 2026-01-01 至 2026-01-07 的七天正向增量样本已实测。Windows 原生库仍为 189,608 条、1,096 天，资料截止 2025-12-31；两库数据不得混写。初始状态检查截至 2026-12-05 检测到 339 个缺失日，本次只下载了前 7 天，剩余 332 天没有写成已同步。它们是NOAA网格分析值，不是173个物理观测站，也不是当前实时资料。

本文所称“全海域”指当前全部 173 个活动分析网格（NOAA 0.25° 原网格的 stride=8 抽样），不是法定海域或连续物理海面。跨格汇总为完成格点的未加权均值。

### 增量同步与水位

数据管理页显示来源水位、目标截止日、活动网格数、缺失日期和 final 修订计数。管理员可“同步缺失日期”，也可对指定一天重新拉取。`GET /api/v1/data/incremental/status` 只读取数据库，不假装 NOAA 已发布未来日期；`POST /api/v1/data/incremental/sync` 和 `/refetch` 创建持久 worker 任务。同步只在完整日期连续推进水位；单日复核只校订该日，不会跳过中间缺口或推进水位。下载失败、外部服务不可用或点数不完整时只记录错误，不写模拟值，也不推进水位。断网、部分网格拒绝和 final SHA 修订路径由合成 PostgreSQL 集成测试覆盖；本轮真实七天样本没有触发 final 数值修订。

2026-12-06 实测：水位从 2025-12-31 推进到 2026-01-07，7 天每天 173 个网格；run 4 / job 7 的 attempt=1，运行 10.253831 秒，新增 1,211 条、跳过 679 条。再次同步返回 `up_to_date`；单日复核 2026-01-07 的 run 5 / job 8 新增 0 条、跳过 270 条。原始任务位置、逐日来源 SHA-256 与数据库快照见 [增量同步证据](docs/evidence/incremental-sync.json)。

### 30年逐日气候态与海洋热浪

当前演示库已导入 **NOAA OISSTv2.1 1991–2020 Hobday 逐日气候态**，共 63,318 行（173 个活动分析格点 × 366 日）。数据由 NOC OceanDataStore 基于 NOAA OISST 公开计算并按 Hobday ±5 天池化，采用 CC0 1.0 许可；它是第三方派生气候态，不是 NOAA 原始逐日文件，也不是物理测站资料。源快照为 `10PM3631NPNXBCH5SAN0`，本地 CSV 的 SHA-256 为 `1d743e6ee83285ce48efc58ba8cda00f016adb87e4d727f99707ee94896aa845`。

在 `backend/` 目录、原生数据库已启动且已安装额外读取依赖时，可生成同样文件到被 Git 忽略的 `.local/`：

```powershell
uv run --with icechunk --with xarray --with zarr --with dask python ../scripts/build_hobday_climatology.py --dataset 1991-2020
```

生成器只读取当前活动格点所需的纬度/经度切片，校验 63,318 行、无 NaN、`p90 >= mean`、格点坐标和 SHA，再写 CSV 与 manifest。当前网页数据管理页只提供 NOAA 观测导入入口；气候态 CSV 通过管理员 `POST /api/v1/data/climatology/import` 上传，不宣称已有图形化上传表单。导入后运行 `POST /api/v1/alerts/mhw/evaluate` 生成事件；当前真实检测结果为 2,546 个事件、173/173 格完成、0 降级、资料截止 2026-01-07。详见[气候态与热浪证据](docs/evidence/climatology-mhw.json)。

## 可用功能

- **海域总览**：离线地理底图、海温/距平空间分布、90日趋势和异常概况。
- **观测数据**：海域、日期、点位筛选，逐点时序、网格目录管理、CSV导出。
- **阈值异常监测**：可配置温度/距平阈值，规则评估、唯一事件与确认审计；与气候态海洋热浪口径物理隔离。
- **海温预测**：1–3日独立模型，持久性基线、60/20/20时间切分、滚动起点回测、MAE/RMSE与经验区间覆盖率；全海域回测冻结格点/资料截止/指纹，逐格并行并支持续跑与下钻。
- **海洋热浪**：已接入 1991–2020 Hobday 30年逐日气候态，可按 `SST > daily p90`、至少5个超阈日和最多2日桥接生成事件；无基线或短样本仍会明确降级，不会输出“无热浪”标签。
- **空间筛选**：总览、网格与观测支持中心经纬度+球面半径；使用受控Haversine函数和包围盒初筛，不安装PostGIS，也不宣称复杂多边形能力。
- **智能问数**：DeepSeek生成SQL并解释结果，显示SQL/结果/查询历史；没有密钥仍可使用安全手写SQL。2026-12-07 已真实调用校内网关 `DeepSeek-V4.1-Flash`，API 与浏览器均返回 190,819 条/截止 2026-01-07，写操作请求被拒绝并写入审计；见 [真实调用证据](docs/evidence/deepseek-real-call.json)。
- **数据管理**：真实资料导入、任务状态、来源与校验信息。
- **系统管理**：三角色账户、操作审计、表行数与索引元数据。

### 阶段 4–6 实测摘要

- 全海域 `horizon=3` 最终运行 `run 2 / job 10`：173/173 完成、0 失败，4 个进程；worker 汇总的评估执行耗时 954.537 秒，任务创建至完成约 959.69 秒。完成格点未加权均值 `selected_mae=0.191312°C`，持久性基线 `0.207756°C`，技能均值 `0.057561`。这不是面积加权海洋平均，也不是 HTTP 端到端基准。
- 真实强杀续跑 `run 3 / job 11`：第 20 格后 `SIGKILL` worker，租约到期后新进程以 attempt=2 接管；先前 20 格未重算，最终 173/173、0 失败。
- 空间精度与权限：`ocean_haversine_km(0,0,0,1)=111.1950802335329 km`，真实库半径+90日查询 7 次执行中位 0.339 毫秒、P95 0.595 毫秒；`ocean_reader` 读取 `users`、`worker_jobs` 均被 42501 拒绝。
- 当前演示库已导入 1991–2020 标准基线：`climatology_status=standard_30y`、`detection_ready=true`、63,318 条逐日统计；真实复核生成 2,546 个事件，173/173 格完成、0 降级，资料截止 2026-01-07。

## 技术与工程保障

FastAPI + Pydantic + SQLAlchemy + psycopg + Alembic；PostgreSQL 12张核心业务表 + 8张阶段扩展表、7个安全视图、2个一致性触发器与1个受控Haversine函数；React + TypeScript + TanStack Query + ECharts。用户密码使用Argon2，API采用JWT并逐次检查账号状态。

AI仅访问科学视图。查询按词法作用域检查CTE及表名，限制函数、类型和表达式；另以独立数据库角色、只读事务、5秒执行限制和500行结果上限保护执行。模型不接触用户表或凭据，也不负责生成正式预测温度。

```powershell
cd backend
uv run pytest -q
uv run ruff check app tests
uv run alembic check
cd ../frontend
npm ci
npm test
npm run build
npx.cmd prettier --check src
```

数据库测试仅使用 `ocean_sentinel_test`，合成夹具逐测试回滚。GitHub Actions执行后端与前端质量门禁，不依赖付费模型调用。真实集成与性能记录见 [验收报告](docs/verification.md)。

## 备份与复核

```powershell
./backend/.venv/Scripts/python.exe scripts/backup_database.py
./backend/.venv/Scripts/python.exe scripts/verify_restore.py
./backend/.venv/Scripts/python.exe scripts/verify_system.py --with-deepseek
./backend/.venv/Scripts/python.exe scripts/verify_query_security.py
```

备份保存在忽略的 `.local/backups`，自选路径必须使用同样被Git忽略的 `.dump` 或 `.backup` 后缀。恢复验证创建新的临时数据库，核对行数、日期和温度总和后移除临时库，不覆盖正式库。`--with-deepseek` 会实际调用已配置接口。

另提供 `docker compose up --build -d` 路径，使用独立 Docker 卷，包含 database、backend、worker 和 web 四服务。2026-12-07 已在独立 project `ocean-sentinel-e2e-20261207` 和全新命名卷完成最终闭环：含镜像构建 65.861 秒四服务 healthy；真实导入 189,608 行后增量到 190,819 行/1,103 日；173/173 格 `horizon=3` 回测 0 失败；导入 63,318 行气候态并生成 2,546 个标准热浪事件；Haversine、安全探针、worker 强杀 attempt=2 接管、pg_dump/pg_restore 和七页浏览器回归均通过。原始结果见 [最终空卷 E2E](docs/evidence/final-empty-volume-e2e.json) 和 [最终浏览器证据](docs/evidence/final-empty-volume-browser.json)；阶段2历史基线仍保留在 [容器端到端证据](docs/evidence/container-e2e.json)。关闭容器栈用 `docker compose down`，命名卷会保留资料。

## 课程交付文档

- [需求规格](docs/requirements.md)、[架构与接口](docs/architecture.md)、[开发流程](docs/development.md)
- [数据库设计与完整数据字典](docs/database-design.md)、[需求追踪矩阵](docs/traceability.md)
- [数据库初始化 SQL、结构快照与查询实例](database/README.md)
- [课程设计报告源稿](docs/course-report.md)、[课程设计报告 PDF](docs/海温智测课程设计报告.pdf)
- [期末答辩 PPT](docs/presentation/海温智测-期末答辩.pptx)、[答辩 PDF](docs/presentation/海温智测-期末答辩.pdf)、[逐页讲稿](docs/presentation/期末答辩-讲稿.md)
- [应用开发演示稿：HTML、PPTX与核验说明](docs/presentation/README.md)
- [架构决策](docs/adr.md)、[测试与运行证据](docs/verification.md)

本项目采用AI辅助开发，分工与使用情况如实记录于报告。提交者需填写个人信息，理解设计与代码，并按课程规定审阅提交材料。

## 结果使用边界

既有单格数值红线基线的训练数据截至 2025-12-31，示范格点 140 的三步聚合 `selected_mae=0.308043°C`、持久性 `0.351250°C`；名义 90% 区间在第二、第三步实测覆盖率均为 84.375%。当前代码在本次 Docker 环境中的同格复跑为直接回测 13.270920 秒、并行入口 `evaluate_cell` 14.044666 秒；早期原生单线程 53.368 秒只作为历史记录，不应再当作当前耗时。

全海域最终基线的资料截止日为 2026-01-07，`horizon=3` 汇总为 173 个完成格点的未加权均值，不代表面积加权或全海域物理平均；逐格范围从 `selected_mae=0.097031°C` 到 `0.391036°C`，不能外推为所有格点或未来时段都具有同样技能。故障续跑证据证明租约接管和已完成格点跳过，不证明断电级持久性或并发吞吐。空间执行时间只指 PostgreSQL 查询，不含 HTTP 与并发开销。

当前海洋热浪结果是基于 1991–2020 第三方派生 Hobday 气候态和截至 2026-01-07 的观测窗口，不是 NOAA 原始逐日算法重算，也不证明事件在窗口外仍持续；事件起止、持续天数和强度必须与资料覆盖一起解读。阈值异常分析仍与海洋热浪表物理隔离。
