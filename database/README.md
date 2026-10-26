# 数据库 SQL 交付

- `init.sql`：由 `alembic upgrade head --sql` 导出的完整首次初始化脚本，包含表、约束、索引、视图、触发器、参考字典及迁移版本记录。仅用于已经准备好角色和空数据库的首次建库。日常启动仍推荐README中的Alembic流程，不要在已有业务库重复运行。
- `schema.sql`：已验收数据库的只读结构审阅快照，来自 `pg_dump --schema-only --no-owner --no-acl`，不含业务数据、用户哈希、账号密码。用于对照课程数据库物理设计，不作为日常升级脚本。
- `queries.sql`：10个真实执行过的只读查询，涵盖多表视图、聚合、窗口函数、连续异常分组、条件统计、月份变化和预测结果。通过同一安全查询执行器验证，结果行数记录在 `docs/evidence/sql-examples.json`。SQL中的140为当前实测数据的示范点位编号，其他部署应从点位目录选择自己的编号。

程序密码和DeepSeek配置来自Git忽略的根`.env`；初始管理员通过 `scripts/bootstrap_user.py` 创建。真实观测需通过NOAA导入流程取得，不把数据库结构脚本中的参考字典当作科学观测数据。
