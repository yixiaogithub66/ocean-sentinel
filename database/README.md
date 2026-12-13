# 数据库 SQL 交付

- `init.sql` 由 `alembic upgrade head --sql` 导出，包含截至 `g4d5e6f7a8b9` 的 20 张业务表、7 个安全视图、2 个一致性触发器、2 个触发器函数及受控 Haversine 函数，以及参考字典和迁移版本记录。仅用于已经准备好角色和空数据库的首次建库，执行时启用 `psql --set ON_ERROR_STOP=1`。日常升级使用根 README 的 Alembic 流程。
- `schema.sql` 来自独立 PostgreSQL 17 空库执行当前 Alembic 后的 `pg_dump --schema-only --no-owner --no-acl`，用于审阅数据库物理设计。快照包含空的 `alembic_version` 表结构，首次建库使用 `init.sql`。导出移除了 PostgreSQL 版本注释和随机 `psql` 限制键，实际工具版本保存在校验证据中。
- `queries.sql`：10个真实执行过的只读查询，涵盖多表视图、聚合、窗口函数、连续异常分组、条件统计、月份变化和预测结果。通过同一安全查询执行器验证，结果行数记录在 `docs/evidence/sql-examples.json`。SQL中的140为当前实测数据的示范点位编号，其他部署应从点位目录选择自己的编号。

程序密码和DeepSeek配置来自Git忽略的根`.env`；初始管理员通过 `scripts/bootstrap_user.py` 创建。真实观测需通过NOAA导入流程取得，不把数据库结构脚本中的参考字典当作科学观测数据。

在仓库根目录使用后端 Python 执行以下校验。默认命令检查 Alembic head、迁移源码指纹、`init.sql` 的当前离线导出内容及两份 SQL 的已验证指纹，干净克隆无需 `.env` 或运行中的数据库。离线导出统一换行并移除行尾空白。后端常规测试中的 `test_sql_assets.py` 同步执行此检查。

```powershell
./backend/.venv/Scripts/python.exe scripts/verify_sql_assets.py
./backend/.venv/Scripts/python.exe scripts/verify_sql_assets.py --database
# 新增或调整迁移后重新导出两份 SQL 及对应证据
./backend/.venv/Scripts/python.exe scripts/verify_sql_assets.py --refresh
```

`--database` 和 `--refresh` 需要 Docker，使用独立的 `postgres:17` 临时容器、随机回环端口和 tmpfs 数据目录，在多个空库分别执行初始化、迁移和快照恢复，结束时移除本次容器。临时随机密码仅通过进程环境传递。校验包含当前迁移版本、完整结构、参考数据、UTF-8 中文内容、条件角色授权和空业务表。结构比较仅去除上述导出噪声，快照恢复与同一 Alembic 导出的独立恢复结果比较，以兼容 PostgreSQL 恢复时对约束表达式的规范化。

2026-12-13 的 PostgreSQL 17.12 实测结果保存在 `docs/evidence/sql-initialization.json`。两种初始化路径得到相同的 4 个海域、1 个 NOAA 来源、2 条阈值规则和 1 条未初始化的水位记录，观测与其他业务记录均为零。该证据同时记录实际数据库、`pg_dump` 和镜像版本，以及逐表行数和对象清单。
