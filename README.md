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

关闭应用：`./scripts/stop-local.ps1`；同时关闭项目数据库：`./scripts/stop-local.ps1 -IncludeDatabase`。只支持一个 API worker，启动锁防止多个实例误处理后台任务。

启动脚本会同时检查浏览器端的API转发与登录路由；如果本工程遗留的前端进程丢失代理，会自动重启恢复。单独诊断可运行 `./backend/.venv/Scripts/python.exe scripts/check_web_gateway.py`，不能只凭首页能打开判断系统可用。

## 导入真实资料

新克隆仓库不携带大型原始资料。登录后在“数据管理”发起 NOAA 导入，推荐日期 `2023-01-01` 至 `2025-12-31`，边界 105–135°E / 5–40°N，stride=8。原始分辨率为0.25°，展示抽样间隔为2°。也可在 API 未运行时通过命令行导入：

```powershell
./backend/.venv/Scripts/python.exe scripts/import_noaa.py --start 2023-01-01 --end 2025-12-31
# 只下载缓存（不入库）：
cd backend
uv run python scripts/fetch_noaa.py --help
```

程序保留原始文件、URL、获取时间、SHA-256和导入批次。经核验的同范围年度缓存可按日切片复用，重复数据由业务唯一键去重。远程失败明确记录失败，不用模拟温度代替。数据源与镜像补日说明见 [data/README.md](data/README.md)。

当前完成验收的本地实例已包含 **189,608 条真实记录、173 个海洋网格、1,096 天**。它们是NOAA网格分析值，不是173个物理观测站，也不是当前实时资料。

## 可用功能

- **海域总览**：离线地理底图、海温/距平空间分布、90日趋势和异常概况。
- **观测数据**：海域、日期、点位筛选，逐点时序、网格目录管理、CSV导出。
- **异常监测**：可配置温度/距平阈值，规则评估、唯一事件与确认审计。
- **海温预测**：1–3日独立模型，持久性基线、60/20/20时间切分、滚动起点回测、MAE/RMSE与经验区间覆盖率。
- **智能问数**：DeepSeek生成SQL并解释结果，显示SQL/结果/查询历史；没有密钥仍可使用安全手写SQL。
- **数据管理**：真实资料导入、任务状态、来源与校验信息。
- **系统管理**：三角色账户、操作审计、表行数与索引元数据。

## 技术与工程保障

FastAPI + Pydantic + SQLAlchemy + psycopg + Alembic；PostgreSQL 12张表、5个安全视图、2个一致性触发器；React + TypeScript + TanStack Query + ECharts。用户密码使用Argon2，API采用JWT并逐次检查账号状态。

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

另提供 `docker compose up --build -d` 路径，使用独立Docker卷。Compose配置已检查；当前机器的验收针对原生Windows运行方式，未将未执行的容器构建标为通过。

## 课程交付文档

- [需求规格](docs/requirements.md)、[架构与接口](docs/architecture.md)、[开发流程](docs/development.md)
- [数据库设计与完整数据字典](docs/database-design.md)、[需求追踪矩阵](docs/traceability.md)
- [数据库初始化 SQL、结构快照与查询实例](database/README.md)
- [课程设计报告源稿](docs/course-report.md)、[课程设计报告 PDF](docs/海温智测课程设计报告.pdf)
- [应用开发演示稿：HTML、PPTX与核验说明](docs/presentation/README.md)
- [架构决策](docs/adr.md)、[测试与运行证据](docs/verification.md)

本项目采用AI辅助开发，分工与使用情况如实记录于报告。提交者需填写个人信息，理解设计与代码，并按课程规定审阅提交材料。

## 结果使用边界

演示数据结束于2025-12-31，因此预测目标日为随后1–3天，页面明确显示实际日期。单网格完整滚动回测约53秒，结果保存后可直接查看。当前实测预测技能来自一个示范格心，不代表全海域；名义90%的区间在第二、第三步测试中的覆盖率为84.375%。阈值异常分析不等同于具备长期气候态支持的海洋热浪检测。
