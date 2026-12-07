# PostgreSQL数据库设计

## 1. 设计目标与逻辑边界

权威存储为PostgreSQL，业务表位于public schema。SQLAlchemy模型负责程序映射，Alembic的显式DDL迁移负责可复现建库。12个核心实体围绕“来源—导入—观测”和“规则/模型—派生结果”两条链组织，身份与审计链独立；阶段2新增`worker_jobs`和`worker_job_items`两张调度表，阶段3新增`ingestion_watermarks`，阶段4新增`forecast_eval_runs`和`forecast_cell_metrics`，阶段5新增`climatology_baselines`、`climatology_daily_stats`和`mhw_events`。原始观测、统计预测、阈值告警和气候态热浪分别存表，避免估计值或不同异常口径混入观测查询。根.env保存本机账号和密钥，数据库视图不暴露身份信息。

日期使用DATE表达资料日；事件时间使用带时区TIMESTAMP并由API序列化为UTC。温度单位为摄氏度。经纬度为WGS84十进制度数，采用DOUBLE PRECISION与范围CHECK。本版不安装PostGIS：矩形范围与教学分区使用数值列及B-tree复合索引，可选中心点+半径查询先做包围盒初筛，再由受控`ocean_haversine_km`计算球面距离；不提供几何索引、复杂多边形或正式海域拓扑结论。

## 2. 概念模型

```mermaid
erDiagram
    SEA_AREAS ||--o{ MONITORING_POINTS : contains
    MONITORING_POINTS ||--o{ OBSERVATIONS : has
    DATA_SOURCES ||--o{ OBSERVATIONS : supplies
    DATA_SOURCES o|--o{ IMPORT_RUNS : identifies
    IMPORT_RUNS o|--o{ OBSERVATIONS : ingests
    MONITORING_POINTS ||--o{ ALERTS : concerns
    ALERT_RULES ||--o{ ALERTS : generates
    OBSERVATIONS o|--o{ ALERTS : evidence
    USERS o|--o{ ALERT_RULES : creates
    USERS o|--o{ ALERTS : acknowledges
    MONITORING_POINTS ||--o{ FORECAST_RUNS : trains
    FORECAST_RUNS ||--o{ FORECASTS : outputs
    MONITORING_POINTS ||--o{ FORECASTS : predicts
    USERS o|--o{ QUERY_LOGS : requests
    USERS o|--o{ AUDIT_LOGS : performs
    USERS {
        int id PK
        string username UK
        string password_hash
        string role
        boolean is_active
    }
    SEA_AREAS {
        int id PK
        string code UK
        string name UK
    }
    MONITORING_POINTS {
        int id PK
        int area_id FK
        string code UK
        float latitude
        float longitude
        string kind
    }
    DATA_SOURCES {
        int id PK
        string code UK
        string url
    }
    IMPORT_RUNS {
        int id PK
        int source_id FK
        date start_date
        date end_date
        string status
        jsonb provenance
    }
    OBSERVATIONS {
        bigint id PK
        int point_id FK
        int source_id FK
        int import_run_id FK
        date observed_on
        float sst
        float anomaly
    }
    ALERT_RULES {
        int id PK
        int created_by FK
        string metric
        string operator
        float threshold
    }
    ALERTS {
        bigint id PK
        int point_id FK
        int rule_id FK
        bigint observation_id FK
        int acknowledged_by FK
        date observed_on
        string status
    }
    FORECAST_RUNS {
        int id PK
        int point_id FK
        date trained_until
        string model_name
        jsonb metrics
    }
    FORECASTS {
        bigint id PK
        int run_id FK
        int point_id FK
        date target_date
        int horizon
        float predicted_sst
    }
    QUERY_LOGS {
        bigint id PK
        int user_id FK
        string question
        string sql
        string status
    }
    AUDIT_LOGS {
        bigint id PK
        int user_id FK
        string action
        string entity_type
        jsonb details
    }
```

ImportRun.source_id在pending阶段允许空值；服务解析来源后填入。Observation.import_run_id允许空值，以便保存资料同时保留导入记录删除后的科学行；当前没有对外删除导入运行的接口。用户外键使用SET NULL使操作记录在账户被数据库维护操作删除后仍保留，常规应用仅停用账户，不硬删除。

## 3. 函数依赖、规范化与受控冗余

从一个包含海域名、坐标、来源URL、温度、规则、模型和操作人的大表出发，首先把每天一个格点的一个来源的观测定义为原子事实，满足第一范式；再将海域、格点、来源和用户从多日重复事实中拆出，消除对复合业务键部分字段的依赖；最后分离来源说明、海域说明和用户属性，避免“point_id→area_id→area_name”等传递依赖留在观测表内。

| 关系 | 主要函数依赖/候选键 | 分解意义 |
|---|---|---|
| users | id→用户属性；username→id | 身份数据只存一次；角色不散落在业务行 |
| sea_areas | id、code、name分别唯一 | 海域名和说明不复制到每日观测 |
| monitoring_points | id、code分别唯一；(latitude,longitude,kind)候选键 | 固定空间身份和业务海域独立管理 |
| data_sources | id、code分别唯一 | URL和许可说明不复制到每条观测 |
| observations | id→所有属性；(point_id,observed_on,source_id)→科学值与来源批次 | 同格点同日期不同来源可以并存，同源导入去重 |
| import_runs | id→请求范围、状态、清单和计数 | 一次获取行为与大量观测的一对多关系独立 |
| alert_rules | id、name分别唯一 | 阈值定义与触发事实分开 |
| alerts | id、(rule_id,point_id,observed_on)分别唯一 | 同一规则同格点每日最多生成一个预警 |
| forecast_runs | id→格点、模型、训练期、指标和参数 | 运行级JSON只存一次 |
| forecasts | id、(run_id,target_date)、(run_id,horizon)分别唯一 | 一次运行的逐步输出分行存储 |
| query_logs/audit_logs | id→不可混合的单次请求/操作记录 | 历史行为与用户当前资料分离 |

核心字典与观测关系按第三范式组织。派生结果存在明确的物理冗余：forecasts.point_id可由run_id确定，target_date可由run.trained_until与horizon确定；保留这些列方便按格点/目标日检索，并用数据库触发器强制一致，不能将该表宣称为严格第三范式。alerts中的actual_value、threshold、severity和message保存触发时的历史快照，即使规则后来变更，也能解释当时为何触发；这是时间语义而不是随意复制当前规则。

metrics、parameters、provenance、details采用JSONB保存变化较大的运行元信息，主要查询键仍为结构化列。JSONB不替代外键、唯一键和事实日期，不把整个系统退化为文档数据库。当前未为JSON路径建立GIN索引，因为主要流程不按JSON内部键过滤；后续需在实际查询与EXPLAIN证据支持下增设。

## 4. 事务与并发控制

1. 请求级Session通过依赖注入创建，异常统一rollback。用户、规则和点位修改与对应AuditLog在同一事务提交；违反唯一键/外键等完整性要求时回滚并返回409。
2. 导入先提交运行记录，再下载/校验资料；批次中的字典、点位和观测在一个资料事务内完成。失败后rollback，再以独立提交保存failed状态与错误，避免“资料写了一半但run显示成功”。已存在观测由唯一键与ON CONFLICT保护。增量任务对单日先按当前活动分析网格坐标校验，缺少任一网格即拒绝写入；只有完整日期才推进`ingestion_watermarks`。final来源SHA变化时才更新已存在观测并在同事务写修订审计。
3. 预警以唯一键(rule_id,point_id,observed_on)和ON CONFLICT DO NOTHING去重；重评不重置已确认的告警。确认用行级锁读取，状态和确认人/时间一起写入。
4. 管理员角色调整使用事务级advisory lock 83627111，串行判断启用管理员人数，防止两个并发降级请求同时删除最后的管理能力。
5. 导入启动由短事务advisory lock `83627110`串行化check-and-insert，阻止不同的`import`与`incremental_sync`同时成为活动摄取任务；`uq_worker_jobs_active_import`部分唯一索引仍对同类型任务提供数据库最终防线。API在事务内创建`worker_jobs`和`import_runs`后立即提交，不再使用`83627112`锁或进程内线程。
6. API不持有单实例锁，也不在启动时改写业务运行。独立worker通过`FOR UPDATE SKIP LOCKED`抢占任务，以租约、15秒心跳和最多3次尝试保证可恢复性；租约过期的running任务可被另一个worker接管，过期工作的终态提交会被拒绝。`83627111`保护最后管理员约束，`83627110`只覆盖短任务创建事务。
7. 预测任务先以pending业务运行入队，worker抢占后置running，再计算并事务性写入输出；错误保留failed运行。任务与业务run按固定映射同步，API重启不影响任务所有权；若业务run已提交完成而worker未写任务终态，接管者保持completed并只补任务终态。增量同步同样由worker执行，同步只按连续完整日期推进水位，单日复核只校订目标日而不推进水位；外部失败只写错误状态。AI查询用独立只读连接执行，QueryLog通过应用连接写入，读账号不能写审计表。

## 5. 安全视图

| 视图 | 行语义与暴露字段 | 主要用途 |
|---|---|---|
| v_observations | 观测与点位/海域/来源JOIN；id、point_id/name/code、latitude/longitude、point_kind、area_id/name/code、observed_on、sst/anomaly、quality_flag、source_id/name | 白名单科学资料查询 |
| v_latest_observations | DISTINCT ON(point_id)，按日期及id降序选择每点一条；列同上 | 最新可用格点比较，保留各点实际资料日 |
| v_alerts | 预警与规则、点位、海域JOIN；科学阈值、状态和确认时间；不含确认账户 | 阈值预警汇总 |
| v_forecasts | 只显示completed运行；run_id、point/area身份、模型、训练截止/创建时间、目标日、步长、预测/上下界 | 区分预测与观测的结果查询 |
| v_area_daily | 按area/date聚合；point_count、mean_sst、mean_anomaly、min_sst、max_sst | 教学分区的抽样格点统计 |
| v_forecast_grid_summary | 回测运行、格点/海域身份与逐格状态、MAE、基线、技巧分、测试起点、真实指标JSON和错误；不含用户或任务payload | 全海域回测总览与逐格下钻 |
| v_mhw_events | 只显示`is_standard_30y=true`基线的Hobday事件；格点/海域身份、起止、持续/超阈天数、均值/最大/累计强度、峰值日、基线年数、SHA和方法；`climatology_status`固定为`standard_30y` | 与静态阈值分离的规范热浪查询 |

七个视图均以security_barrier=true创建。独立ocean_reader只被授予这些视图的SELECT和schema USAGE，不拥有基本表权限；默认只读、语句超时以及请求级只读事务形成额外防线。视图内的安全屏障不代替AST验证，也不把格点算术平均解释为等面积或全海域平均。AI的SQL必须仍通过统一守卫。

## 6. 数据库触发器

- `trg_historical_point_coordinates`：更新monitoring_points之前比较latitude/longitude/kind，若该点已有观测或预测运行则抛出23514约束错误，要求创建新点保留历史语义。名字、启用状态和分区可由管理接口修改。
- `trg_forecast_run_consistency`：写入或修改forecasts之前，读取对应run；格点不一致、训练截止为空或目标日期不等于训练截止加步长均拒绝，防止冗余列漂移。

## 7. 索引策略与查询路径

主键和UNIQUE由PostgreSQL自动形成索引。观测除幂等业务键外，建立(point_id,observed_on)、(observed_on,point_id)及source_id索引，对应单点时序、最新日/日期范围和来源关联；两个顺序不同的复合索引服务不同的前导列过滤。网格的(area_id,is_active)支持海域启用点检索，经纬度复合索引用于范围筛选。预警(status,observed_on)、(point_id,observed_on)支持工作台与单点回查；预测运行(point_id,created_at)和结果(point_id,target_date)支持最近运行及目标日检索；查询日志(user_id,created_at)支持本人历史分页，审计与导入的时间索引用于倒序列表。

索引会增加写入、空间和维护成本，因此本版不为每列建索引。对小表或返回大比例行的聚合，执行器选择顺序扫描可能合理；不能以“必须命中索引”作为性能结论。真实数据的EXPLAIN ANALYZE、行数和耗时应与机器、SQL、缓存条件同时记录在verification中。

## 8. 迁移链与维护

`4985e54cba1e`创建12张核心表及全部模型约束/索引；`8c71e90ca4bf`创建五视图与两个触发器；`c10a760994ab`加入四个教学分区、NOAA来源和提供方距平±2°C默认阈值；`a8d4c2e6f1b3`新增`worker_jobs`、`worker_job_items`，并为`import_runs`、`forecast_runs`加入可空`job_id`；`b9f1c3d4e2a7`新增增量水位与成熟度，并扩展增量任务类型；`c0a1b2c3d4e5`规范化两个CHECK约束名；`d1a2b3c4e5f6`新增全海域回测运行、逐格指标表和第六个安全视图；`e2b3c4d5f6a7`给逐格预测标注`forecast_runs.eval_run_id`并强化回测计数约束；`f3c4d5e6a7b8`新增气候态基线、逐日统计、事件和第七个视图；`g4d5e6f7a8b9`新增受控`ocean_haversine_km`。seed只有参考元数据，没有伪造观测。管理员凭据由bootstrap从根.env建立，不写进迁移或Git。

所有表的实际列、键、约束及索引如下。该字典由本仓库ORM结构生成并补充业务说明，变更模型后必须同步迁移和文档。

<!-- DATA_DICTIONARY -->

### users

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK；自动序列 | 用户主键 |
| username | VARCHAR(64) | 否 | UNIQUE | 登录名 |
| password_hash | VARCHAR(255) | 否 | — | Argon2密码哈希 |
| display_name | VARCHAR(100) | 否 | — | 中文显示名 |
| role | VARCHAR(16) | 否 | 默认 viewer | admin/analyst/viewer |
| is_active | BOOLEAN | 否 | 默认 true | 账户是否启用 |
| created_at | TIMESTAMP WITH TIME ZONE | 否 | 默认 now() | 创建UTC时间 |
| updated_at | TIMESTAMP WITH TIME ZONE | 否 | 默认 now() | 修改UTC时间 |

业务约束：

- `ck_users_valid_role`：CHECK (role IN ('admin','analyst','viewer'))。
- `uq_users_username`：UNIQUE (username)。

### sea_areas

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK；自动序列 | 海域主键 |
| name | VARCHAR(100) | 否 | UNIQUE | 教学分区名称 |
| code | VARCHAR(32) | 否 | UNIQUE | 稳定业务编码 |
| description | TEXT | 否 | 默认  | 教学分区定义与适用范围 |

业务约束：

- `uq_sea_areas_code`：UNIQUE (code)。
- `uq_sea_areas_name`：UNIQUE (name)。

### monitoring_points

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK；自动序列 | 点位主键 |
| area_id | INTEGER | 否 | FK→sea_areas.id；ON DELETE RESTRICT | 所属教学分区 |
| name | VARCHAR(120) | 否 | — | 显示名称 |
| code | VARCHAR(64) | 否 | UNIQUE | 稳定点位编码 |
| latitude | FLOAT | 否 | — | WGS84纬度 |
| longitude | FLOAT | 否 | — | WGS84经度 |
| kind | VARCHAR(32) | 否 | 默认 analysis_cell | analysis_cell或physical_station |
| is_active | BOOLEAN | 否 | 默认 true | 是否参与监测 |
| created_at | TIMESTAMP WITH TIME ZONE | 否 | 默认 now() | 创建UTC时间 |

业务约束：

- `ck_monitoring_points_latitude_range`：CHECK (latitude BETWEEN -90 AND 90)。
- `ck_monitoring_points_longitude_range`：CHECK (longitude BETWEEN -180 AND 180)。
- `ck_monitoring_points_valid_kind`：CHECK (kind IN ('analysis_cell','physical_station'))。
- `uq_monitoring_points_code`：UNIQUE (code)。
- `uq_point_coordinates_kind`：UNIQUE (latitude, longitude, kind)。

显式索引：

- `ix_monitoring_points_area_active` (area_id, is_active)。
- `ix_monitoring_points_lat_lon` (latitude, longitude)。

### data_sources

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK；自动序列 | 来源主键 |
| name | VARCHAR(200) | 否 | — | 提供方产品名称 |
| code | VARCHAR(64) | 否 | UNIQUE | 稳定来源编码 |
| url | TEXT | 否 | — | 来源URL |
| description | TEXT | 否 | 默认  | 资料语义说明 |
| license | TEXT | 否 | 默认 Public domain / NOAA | 许可与引用要求 |
| created_at | TIMESTAMP WITH TIME ZONE | 否 | 默认 now() | 登记UTC时间 |

业务约束：

- `uq_data_sources_code`：UNIQUE (code)。

### import_runs

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK；自动序列 | 导入运行主键 |
| source_id | INTEGER | 是 | FK→data_sources.id；ON DELETE RESTRICT | 来源，pending可为空 |
| status | VARCHAR(16) | 否 | 默认 pending | pending/running/completed/failed |
| start_date | DATE | 否 | — | 请求资料起始日 |
| end_date | DATE | 否 | — | 请求资料截止日 |
| bounds | JSONB | 否 | 默认 {} | 请求空间范围JSON |
| stride | INTEGER | 否 | 默认 8 | 原生网格抽样步长 |
| started_at | TIMESTAMP WITH TIME ZONE | 否 | 默认 now() | 启动UTC时间 |
| finished_at | TIMESTAMP WITH TIME ZONE | 是 | — | 结束UTC时间 |
| records_imported | INTEGER | 否 | 默认 0 | 本批新插入观测数 |
| records_skipped | INTEGER | 否 | 默认 0 | 重复或跳过计数 |
| error_message | TEXT | 是 | — | 失败原因 |
| provenance | JSONB | 否 | 默认 {} | 请求URL/文件sha256/取回时间/覆盖等清单 |

业务约束：

- `ck_import_runs_nonnegative_counts`：CHECK (records_imported >= 0 AND records_skipped >= 0)。
- `ck_import_runs_ordered_dates`：CHECK (end_date >= start_date)。
- `ck_import_runs_valid_status`：CHECK (status IN ('pending','running','completed','failed'))。
- `ck_import_runs_valid_stride`：CHECK (stride BETWEEN 1 AND 80)。

显式索引：

- `ix_import_runs_started_at` (started_at)。

### observations

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | BIGINT | 否 | PK；自动序列 | 观测主键 |
| point_id | INTEGER | 否 | FK→monitoring_points.id；ON DELETE RESTRICT | 分析格点/测站身份 |
| source_id | INTEGER | 否 | FK→data_sources.id；ON DELETE RESTRICT | 科学资料来源 |
| import_run_id | INTEGER | 是 | FK→import_runs.id；ON DELETE SET NULL | 首次写入的导入运行 |
| observed_on | DATE | 否 | — | 资料日期 |
| sst | FLOAT | 否 | — | 海表温度摄氏度 |
| anomaly | FLOAT | 是 | — | 提供方气候态距平摄氏度，可缺测 |
| quality_flag | VARCHAR(64) | 否 | 默认 provider_analysis | 资料类别/质量标签 |
| created_at | TIMESTAMP WITH TIME ZONE | 否 | 默认 now() | 入库UTC时间 |

业务约束：

- `ck_observations_plausible_anomaly`：CHECK (anomaly IS NULL OR anomaly BETWEEN -25 AND 25)。
- `ck_observations_plausible_sst`：CHECK (sst BETWEEN -5 AND 45)。
- `uq_observation_point_date_source`：UNIQUE (point_id, observed_on, source_id)。

显式索引：

- `ix_observations_date_point` (observed_on, point_id)。
- `ix_observations_point_date` (point_id, observed_on)。
- `ix_observations_source` (source_id)。

### alert_rules

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK；自动序列 | 规则主键 |
| name | VARCHAR(120) | 否 | — | 规则名称 |
| metric | VARCHAR(16) | 否 | — | sst或anomaly |
| operator | VARCHAR(2) | 否 | — | 大于/大于等于/小于/小于等于 |
| threshold | FLOAT | 否 | — | 阈值摄氏度 |
| severity | VARCHAR(16) | 否 | 默认 warning | info/warning/critical |
| is_active | BOOLEAN | 否 | 默认 true | 是否启用 |
| created_by | INTEGER | 是 | FK→users.id；ON DELETE SET NULL | 创建账户 |
| created_at | TIMESTAMP WITH TIME ZONE | 否 | 默认 now() | 创建UTC时间 |
| updated_at | TIMESTAMP WITH TIME ZONE | 否 | 默认 now() | 修改UTC时间 |

业务约束：

- `ck_alert_rules_valid_metric`：CHECK (metric IN ('sst','anomaly'))。
- `ck_alert_rules_valid_operator`：CHECK (operator IN ('>','>=','<','<='))。
- `ck_alert_rules_valid_severity`：CHECK (severity IN ('info','warning','critical'))。
- `uq_alert_rule_name`：UNIQUE (name)。

### alerts

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | BIGINT | 否 | PK；自动序列 | 预警主键 |
| point_id | INTEGER | 否 | FK→monitoring_points.id；ON DELETE RESTRICT | 触发点位 |
| rule_id | INTEGER | 否 | FK→alert_rules.id；ON DELETE RESTRICT | 触发规则 |
| observation_id | BIGINT | 是 | FK→observations.id；ON DELETE RESTRICT | 触发观测证据 |
| observed_on | DATE | 否 | — | 触发资料日 |
| severity | VARCHAR(16) | 否 | — | 触发时级别快照 |
| status | VARCHAR(16) | 否 | 默认 active | active或acknowledged |
| message | TEXT | 否 | — | 触发时说明快照 |
| actual_value | FLOAT | 否 | — | 触发时实际值 |
| threshold | FLOAT | 否 | — | 触发时阈值快照 |
| acknowledged_by | INTEGER | 是 | FK→users.id；ON DELETE SET NULL | 确认账户 |
| acknowledged_at | TIMESTAMP WITH TIME ZONE | 是 | — | 确认UTC时间 |
| created_at | TIMESTAMP WITH TIME ZONE | 否 | 默认 now() | 生成UTC时间 |

业务约束：

- `ck_alerts_acknowledgement_consistent`：CHECK ((status = 'active' AND acknowledged_at IS NULL AND acknowledged_by IS NULL) OR (status = 'acknowledged' AND acknowledged_at IS NOT NULL))。
- `ck_alerts_valid_severity`：CHECK (severity IN ('info','warning','critical'))。
- `ck_alerts_valid_status`：CHECK (status IN ('active','acknowledged'))。
- `uq_alert_rule_point_date`：UNIQUE (rule_id, point_id, observed_on)。

显式索引：

- `ix_alerts_point_date` (point_id, observed_on)。
- `ix_alerts_status_date` (status, observed_on)。

### forecast_runs

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK；自动序列 | 预测运行主键 |
| point_id | INTEGER | 否 | FK→monitoring_points.id；ON DELETE RESTRICT | 建模点位 |
| job_id | BIGINT | 是 | FK→worker_jobs.id；ON DELETE SET NULL | 产生该运行的持久任务；历史运行可空 |
| eval_run_id | INTEGER | 是 | FK→forecast_eval_runs.id；ON DELETE CASCADE | 全海域回测产生时为所属评估；普通预测为NULL |
| model_name | VARCHAR(100) | 否 | 默认 pending | 实际选定模型名 |
| status | VARCHAR(16) | 否 | 默认 pending | pending/running/completed/failed |
| trained_until | DATE | 是 | — | 训练资料最后日期 |
| horizon | INTEGER | 否 | 默认 3 | 预测最大步长1至3日 |
| metrics | JSONB | 否 | 默认 {} | 真实回测指标/划分/覆盖率JSON |
| parameters | JSONB | 否 | 默认 {} | 模型参数/特征配置JSON |
| error_message | TEXT | 是 | — | 失败原因 |
| created_at | TIMESTAMP WITH TIME ZONE | 否 | 默认 now() | 运行创建UTC时间 |
| finished_at | TIMESTAMP WITH TIME ZONE | 是 | — | 完成UTC时间 |

业务约束：

- `ck_forecast_runs_valid_horizon`：CHECK (horizon BETWEEN 1 AND 3)。
- `ck_forecast_runs_valid_status`：CHECK (status IN ('pending','running','completed','failed'))。

显式索引：

- `ix_forecast_runs_point_created` (point_id, created_at)。
- `ix_forecast_runs_job_id` (job_id)。
- `ix_forecast_runs_eval_run_id` (eval_run_id)；`uq_forecast_runs_eval_point` (eval_run_id,point_id)。

### forecasts

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | BIGINT | 否 | PK；自动序列 | 预测输出主键 |
| run_id | INTEGER | 否 | FK→forecast_runs.id；ON DELETE CASCADE | 所属预测运行 |
| point_id | INTEGER | 否 | FK→monitoring_points.id；ON DELETE RESTRICT | 冗余点位，触发器保持与run一致 |
| target_date | DATE | 否 | — | 预测目标日，触发器约束 |
| horizon | INTEGER | 否 | — | 1至3日步长 |
| predicted_sst | FLOAT | 否 | — | 预测海温摄氏度 |
| lower_bound | FLOAT | 是 | — | 经验区间下界 |
| upper_bound | FLOAT | 是 | — | 经验区间上界 |

业务约束：

- `ck_forecasts_ordered_interval`：CHECK (lower_bound IS NULL OR upper_bound IS NULL OR lower_bound <= upper_bound)。
- `ck_forecasts_valid_horizon`：CHECK (horizon BETWEEN 1 AND 3)。
- `uq_forecast_run_horizon`：UNIQUE (run_id, horizon)。
- `uq_forecast_run_target`：UNIQUE (run_id, target_date)。

显式索引：

- `ix_forecasts_point_date` (point_id, target_date)。

### query_logs

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | BIGINT | 否 | PK；自动序列 | SQL请求日志主键 |
| user_id | INTEGER | 是 | FK→users.id；ON DELETE SET NULL | 请求账户 |
| question | TEXT | 否 | — | 用户问题或手动SQL标签 |
| sql | TEXT | 是 | — | 生成/提交SQL |
| provider | VARCHAR(32) | 否 | — | DeepSeek或manual |
| model | VARCHAR(100) | 是 | — | 实际配置模型名 |
| status | VARCHAR(16) | 否 | — | success/error/blocked |
| row_count | INTEGER | 否 | 默认 0 | 实际返回行数 |
| elapsed_ms | FLOAT | 否 | 默认 0 | 数据库执行耗时毫秒 |
| error_message | TEXT | 是 | — | 失败/阻止原因 |
| created_at | TIMESTAMP WITH TIME ZONE | 否 | 默认 now() | 请求记录UTC时间 |

业务约束：

- `ck_query_logs_nonnegative_metrics`：CHECK (row_count >= 0 AND elapsed_ms >= 0)。
- `ck_query_logs_valid_status`：CHECK (status IN ('success','error','blocked'))。

显式索引：

- `ix_query_logs_user_created` (user_id, created_at)。

### audit_logs

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | BIGINT | 否 | PK；自动序列 | 管理审计主键 |
| user_id | INTEGER | 是 | FK→users.id；ON DELETE SET NULL | 操作账户，系统恢复可空 |
| action | VARCHAR(80) | 否 | — | 操作类型 |
| entity_type | VARCHAR(80) | 否 | — | 实体类型 |
| entity_id | VARCHAR(80) | 是 | — | 目标实体标识 |
| details | JSONB | 否 | 默认 {} | 变更摘要JSON，不含密码 |
| created_at | TIMESTAMP WITH TIME ZONE | 否 | 默认 now() | 记录UTC时间 |

业务约束：

- 除主键/外键外无额外CHECK或UNIQUE。

显式索引：

- `ix_audit_logs_created_at` (created_at)。

## 9. 阶段2 可恢复任务扩展

`a8d4c2e6f1b3`采用expand迁移，不修改既有主键、既有5个视图列签名或历史观测。

### worker_jobs

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | BIGINT | 否 | PK；自动序列 | 调度任务主键 |
| job_type | VARCHAR(32) | 否 | CHECK | import/incremental_sync/forecast/forecast_eval/climatology_import |
| status | VARCHAR(16) | 否 | 默认 queued | queued/running/retrying/completed/failed |
| idempotency_key | VARCHAR(200) | 否 | UNIQUE | 请求幂等键；活动任务复用，终结后可生成新键 |
| lease_owner | VARCHAR(200) | 是 | — | 当前worker实例标识 |
| lease_expires_at | TIMESTAMPTZ | 是 | — | 租约到期时间 |
| heartbeat_at | TIMESTAMPTZ | 是 | — | 最近心跳时间 |
| attempt_count | INTEGER | 否 | 默认0 | 已尝试次数 |
| max_attempts | INTEGER | 否 | 默认3 | 最大尝试次数 |
| payload | JSONB | 否 | 默认{} | 任务参数 |
| error_message | TEXT | 是 | — | 最近失败原因 |
| created_at / finished_at | TIMESTAMPTZ | 否/是 | 默认now() | 创建与完成时间 |

约束与索引：

- `ck_worker_jobs_valid_job_type`、`ck_worker_jobs_valid_status`、`ck_worker_jobs_valid_attempts`。
- `uq_worker_jobs_idempotency_key`保证幂等键唯一。
- `ix_worker_jobs_claim`只覆盖活动状态，供SKIP LOCKED抢占。
- `uq_worker_jobs_active_import`为部分唯一索引，阻止同类活动导入/增量重复；跨类型摄取互斥由创建任务时的`83627110`短事务锁配合完成。

### worker_job_items

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | BIGINT | 否 | PK；自动序列 | 分片主键 |
| job_id | BIGINT | 否 | FK→worker_jobs.id；ON DELETE CASCADE | 所属任务 |
| item_key | VARCHAR(200) | 否 | UNIQUE(job_id,item_key) | 稳定分片键，如point_id |
| status | VARCHAR(16) | 否 | 默认queued | 分片状态 |
| attempt_count | INTEGER | 否 | 默认0 | 分片尝试次数 |
| started_at / finished_at | TIMESTAMPTZ | 是 | — | 分片起止时间 |
| error_message | TEXT | 是 | — | 分片失败原因 |

### ingestion_watermarks

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK；自动序列 | 来源水位主键 |
| source_id | INTEGER | 否 | FK→data_sources.id；UNIQUE索引 | 每个来源一条水位 |
| latest_complete_date | DATE | 是 | — | 最近一个全部活动分析网格齐全的日期 |
| last_attempted_date | DATE | 是 | — | 最近一次尝试日期 |
| last_success_at | TIMESTAMPTZ | 是 | — | 最近一次完整性成功时间 |
| last_error | TEXT | 是 | — | 最近失败原因；不推进水位 |
| revision_count | INTEGER | 否 | 默认0 | final修订点值累计 |
| updated_at | TIMESTAMPTZ | 否 | 默认now() | 更新时间 |

### import_runs.data_maturity

`data_maturity`取值为`preliminary`或`final`，默认`final`。历史运行回填为`final`，没有可验证的preliminary官方入口时不伪造初步状态。

### 业务运行关联

- `import_runs.job_id`与`forecast_runs.job_id`均为可空外键，`ON DELETE SET NULL`。
- 历史v1.0运行保持`job_id IS NULL`，界面解释为“历史单进程记录”。
- 任务状态机维护调度状态到业务状态的唯一映射：queued/retrying→pending、running→running、completed→completed、failed→failed。
- 持久worker任务是唯一执行路径。API不再提供进程内后台分支；历史v1.0运行的`job_id`仍可为空，界面显示为历史单进程记录。

### 回滚

`downgrade`先删除两业务表的`job_id`外键、索引和列，再删除分片表与任务表；不触碰任何观测、预警、预测值或既有触发器。

## 10. 阶段4 全海域预测评估扩展

`d1a2b3c4e5f6`为expand迁移，不改既有预测表和五视图列签名。全海域回测仍使用每个格点既有的`backtest_and_predict`实现；新表只保存运行编排状态和逐格结果。成功格点在同一事务内另有`forecast_runs`/`forecasts`业务输出。

### forecast_eval_runs

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK；自动序列 | 全海域回测运行主键 |
| job_id | BIGINT | 是 | FK→worker_jobs.id；ON DELETE SET NULL | 执行任务的持久标识 |
| status | VARCHAR(16) | 否 | 默认pending；CHECK | pending/running/completed/failed |
| horizon | INTEGER | 否 | 默认3；CHECK 1–3 | 最大预测步长 |
| requested_points | INTEGER | 否 | 默认0；CHECK非负 | 本次识别的活动分析格点数 |
| completed_points / failed_points | INTEGER | 否 | 默认0；CHECK非负 | 已完成与失败格点数 |
| summary | JSONB | 否 | 默认{} | 实测耗时、进程数、未加权MAE均值/范围与口径说明 |
| parameters | JSONB | 否 | 默认{} | 实际horizon、滚动起点步长、进程数、来源代码 |
| error_message | TEXT | 是 | — | 运行级错误 |
| created_at / finished_at | TIMESTAMPTZ | 否/是 | 默认now() | 创建与完成时间 |

显式索引：`ix_forecast_eval_runs_job_id`、`ix_forecast_eval_runs_status_created (status,created_at)`。

### forecast_cell_metrics

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | BIGINT | 否 | PK；自动序列 | 逐格结果主键 |
| eval_run_id | INTEGER | 否 | FK→forecast_eval_runs.id；ON DELETE CASCADE | 所属回测运行 |
| point_id | INTEGER | 否 | FK→monitoring_points.id；ON DELETE RESTRICT | 分析格点 |
| status | VARCHAR(16) | 否 | 默认pending；CHECK | pending/running/completed/failed |
| selected_model | VARCHAR(100) | 是 | — | 统一模型名或按步长选择标记 |
| trained_until | DATE | 是 | — | 该格点连续历史最后日期 |
| test_origin_count | INTEGER | 否 | 默认0；CHECK非负 | 各步长测试起点数之和 |
| selected_mae / baseline_mae / model_mae | FLOAT | 是 | — | 选定模型、持续性基线、候选模型测试MAE |
| skill | FLOAT | 是 | — | 相对基线技巧分；基线为0时可空 |
| metrics | JSONB | 否 | 默认{} | 完整时间切分、逐步长指标与覆盖率 |
| error_message | TEXT | 是 | — | 单格失败原因 |
| created_at | TIMESTAMPTZ | 否 | 默认now() | 结果创建时间 |

`uq_forecast_cell_metrics_run_point (eval_run_id,point_id)`保证每格一行；`ix_forecast_cell_metrics_run_status`服务运行内状态汇总，`ix_forecast_cell_metrics_point`服务点位回查。单格失败不阻断其他格点；重试只重算未完成格点。运行汇总为完成格点的未加权均值，不是面积加权海洋均值。

### 回滚

`d1a2b3c4e5f6`的`downgrade`只删除第六视图、逐格指标表和回测运行表及其索引。既有观测、单格预测、预警和任务表不被改写；在隔离测试库已执行`c0a1b2c3d4e5 → d1a2b3c4e5f6 → c0a1b2c3d4e5 → d1a2b3c4e5f6`往返。

## 11. 阶段5 气候态与海洋热浪扩展

`f3c4d5e6a7b8`只新增气候态/热浪对象，不改变`alert_rules`、`alerts`或其确认流程。三张表构成“上传基线元数据—逐格逐日P90—Hobday事件”链；只有标准30年基线的事件能进入安全视图。

### climatology_baselines

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK；自动序列 | 气候态文件批次 |
| source_id | INTEGER | 否 | FK→data_sources.id；RESTRICT | 科学来源 |
| name / source_url | VARCHAR(200) / TEXT | 否 | — | 操作员名称与来源地址 |
| sha256 | VARCHAR(64) | 否 | UNIQUE | 整文件哈希，阻止重复导入 |
| baseline_years | INTEGER | 否 | CHECK 1–100 | 文件中的最小基线年数 |
| point_count / day_count / row_count | INTEGER | 否 | CHECK | 实际形状；必须满足row_count=point_count×day_count |
| is_standard_30y | BOOLEAN | 否 | 默认false | 仅baseline_years≥30允许为true |
| imported_by | INTEGER | 是 | FK→users.id；SET NULL | 操作员 |
| imported_at | TIMESTAMPTZ | 否 | 默认now() | 导入时间 |

### climatology_daily_stats

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | BIGINT | 否 | PK；自动序列 | 逐日统计主键 |
| baseline_id | INTEGER | 否 | FK→climatology_baselines.id；CASCADE | 所属文件批次 |
| point_id | INTEGER | 否 | FK→monitoring_points.id；RESTRICT | 分析格点 |
| day_of_year | INTEGER | 否 | CHECK 1–366 | 含2月29日的日序 |
| mean_sst / p90_sst | FLOAT | 否 | CHECK−5–45且p90≥mean | 热浪强度与阈值 |
| baseline_years | INTEGER | 否 | CHECK 1–100 | 该行实际样本年数 |

唯一键`uq_climatology_daily_stats_point_day (baseline_id,point_id,day_of_year)`；`(point_id,day_of_year)`与`baseline_id`索引分别服务逐点时序和批次删除/查询。文件不完整、重复点日、SHA不符、p90倒置或30年门槛不符都在写入前拒绝。

### mhw_events

| 字段 | PostgreSQL类型 | 可空 | 键/默认值 | 含义 |
|---|---|---|---|---|
| id | BIGINT | 否 | PK；自动序列 | 热浪事件主键 |
| baseline_id / point_id | INTEGER | 否 | FK；CASCADE / RESTRICT | 检测基线与格点 |
| start_date / end_date | DATE | 否 | CHECK end≥start | 首末超阈日 |
| duration_days | INTEGER | 否 | CHECK≥5 | 含桥接日的日历持续 |
| exceedance_days | INTEGER | 否 | CHECK5≤exceedance≤duration | 实际SST>p90天数 |
| mean_intensity / max_intensity / cumulative_intensity | FLOAT | 否 | — | `SST−逐日mean`的均值、最大、累计 |
| peak_date | DATE | 否 | CHECK在事件内 | 最大强度日，并列取最早 |
| created_at | TIMESTAMPTZ | 否 | 默认now() | 生成时间 |

唯一键`uq_mhw_events_baseline_point_start`保证同一基线/格点/起始日幂等；点-起始日与起始日索引支持列表。检测事务先删除所选基线旧事件再插入新结果，避免重复累积。无基线或短基线不进入该表。

### v_mhw_events 与降级

视图仅JOIN`is_standard_30y=true`且`kind='analysis_cell'`的事件，暴露基线年数、SHA、固定`climatology_status='standard_30y'`、方法及“NOAA网格分析非物理测站”口径。API的`baseline_unavailable`或`short_sample_degraded`状态返回空事件并明确不可判定；不能用“零事件”表示“无热浪”。

## 12. 阶段6 球面距离

`g4d5e6f7a8b9`创建：

```sql
public.ocean_haversine_km(
  lat1 double precision, lon1 double precision,
  lat2 double precision, lon2 double precision
) RETURNS double precision
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
```

公式使用WGS84平均地球半径6371.0088km和`asin(sqrt(haversine))`，把浮点域裁剪到1。未安装PostGIS；函数只返回距离，不创建几何类型。API先用纬度/经度包围盒缩小候选，再调用函数精确过滤；三参数缺失任一即422。`ocean_app`和`ocean_reader`获得EXECUTE，SQL Guard的函数白名单只精确放行该名称。迁移`downgrade`删除函数，不触碰点位或观测。
