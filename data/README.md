# 海温数据、来源与科学边界

本系统使用 NOAA NCEI **OISST v2.1 日海表温度 Level-4 网格分析**。0.25° 网格值由卫星、船舶、浮标等多源资料融合、插值形成；系统中的监测点是 `analysis_cell`，不是物理测站，也不是系统现场采集。没有资料时展示空状态，不生成替代观测。

## 官方来源

- [NOAA NCEI 产品介绍](https://www.ncei.noaa.gov/products/optimum-interpolation-sst)
- [数据集 DOI 与引用入口](https://doi.org/10.25921/RE9P-PT57)
- [NOAA CoastWatch ERDDAP 最终版元数据](https://coastwatch.pfeg.noaa.gov/erddap/info/ncdcOisst21Agg/index.html)
- [NOAA PSL OISST v2 高分辨率数据介绍](https://psl.noaa.gov/data/gridded/data.noaa.oisst.v2.highres.html)
- [NOAA PSL 官方年度文件目录](https://psl.noaa.gov/thredds/catalog/Datasets/noaa.oisst.v2.highres/catalog.html)

代码先请求 CoastWatch 的 `ncdcOisst21Agg.csv`。该镜像时间轴存在实际缺日，ERDDAP 的日期端点还可能匹配到请求范围外最近一天。导入器保留精确响应，移除越界日期，只从 NOAA PSL 同一 OISST v2.1 产品的 `sst.day.mean.YYYY.nc` 和 `sst.day.anom.YYYY.nc` 补取缺失日期。PSL 原始 NetCDF 和每文件 URL、下载 UTC 时间、SHA-256 都保留在忽略目录。补取是下载真实数据，不进行插值、重采样或合成补齐。任一必需下载/校验失败，整批观测和新增网格回滚，并保留失败任务状态。

2026-10-26 实际核对 CoastWatch 2023–2025 时间轴时，发现缺少以下 14 日：2023-02-01，2023-12-19、21、23–31，2024-03-31，2025-06-22。复现时以本地 manifest 为准；上游镜像可能修复，不应把本记录当作当前实时完整性保证。

两镜像相容性不只按字段名称判断：实际 PSL 原件声明 `Version 2.1`、SST/anomaly 单位 `degC`，全局注释明确 anomaly 基准为 `1971-2000 OI.v2 SST`，提供方为 NOAA/NCEI。导入器强制验证这些元数据，并验证纬经格心与预期抽样数组完全相同。另实际比较 2023-01-01、2024-04-01、2025-06-23 每日 173 个海洋格心的两个镜像值，SST 最大绝对差约 0.000001603°C，anomaly 最大差约 0.000000182°C，全部在 0.00001°C 内，符合 float32 与 CSV 文本精度差。它验证这些抽样日的一致性，不能保证所有日期或未来产品修订完全相同。

PSL 以当日 00:00 标识日分析，CoastWatch 的时间轴以 12:00 标识该日中心；两者都是同一 UTC 日的日分析产品。转换保留日历日期，并把 PSL 日标签规范为 CSV 的 12:00 标签，不把它解释为正午瞬时观测，不作 12 小时海温插值。14 个缺日按 6 个连续日期段分别取得 SST 与 anomaly，共 **12 个修补原始 NetCDF**；三年各一日的相容性检查另存 **6 个校验原始 NetCDF**。

## 默认历史样本与复现

默认下载 2023-01-01 至 2025-12-31，边界 105–135°E、5–40°N。原生网格中心向范围内对齐；`stride=8` 表示每八个原生网格取一个点，展示抽样间距为 2°，产品原生分辨率仍为 0.25°。经向中心为 105.125、107.125、…、133.125°E；纬向中心为 5.125、7.125、…、39.125°N，共 270 个候选中心，陆地点缺测被排除。数据库中的海洋点数和观测行数以实际导入结果为准。

本次实际获得 **173 个海洋网格、1096 日、189,608 条有效观测**，其中 2023 年 63,145 条、2024 闰年 63,318 条、2025 年 63,145 条。106,312 条陆地/缺测候选行未作为观测入库；有效行中 anomaly 缺失与越界均为 0。三份送入解析器的年度 CSV 约 14.8 MB。原件、来源 manifest、实际 PostgreSQL 写入与模型指标证据汇总在 `docs/evidence/science.json`。

在 `backend/` 执行：

```powershell
.venv/Scripts/python.exe scripts/fetch_noaa.py --start 2023-01-01 --end 2025-12-31 --stride 8
```

下载命令不要求数据库在线；Python 依赖需已安装。管理员登录后可通过“数据管理”提交同样范围的后台导入。网络有上限、超时与重试；请求最多 1000 个空间网格、150 万个候选日网格行，避免无界下载。

`data/raw/` 整体不进入 Git，包含年度 CSV、`.manifest.json`、PSL 缺日 NetCDF 与 metadata 快照。年度 manifest 的 `sha256` 对应最终送入解析器的 CSV；若该文件由两官方镜像合并，`source_artifacts` 另外给出精确 ERDDAP 响应及每个 NetCDF 原件的校验和，`mirror_retrieved_dates` 列出真实补取日期，`transformations` 描述转换。数据库 `import_runs.provenance` 同步保存可移植来源信息，不暴露计算机本地路径。精确请求缓存校验 URL 与 SHA-256；较大时间范围缓存也可在产品、边界、步长一致且校验和通过后按日期筛选，保留原 URL/校验和并在 `cache_selection` 中记录选择过程。checksum 证明本地完整性，不是 NOAA 数字签名或永久版本锁定。

## 30年逐日气候态

海洋热浪使用 NOC OceanDataStore 发布的 **NOAA OISSTv2.1 Daily Climatology (1991–2020)**。底层为 NOAA NCEI OISST v2.1 0.25° 网格分析，NOC 按 Hobday et al. 2016 的 ±5 天池化生成逐日均值、p10 和 p90。STAC 元数据标注 CC0 1.0；它是第三方派生气候态，不是 NOAA 直接发布的原始逐日文件。

- [1991–2020 STAC Item](https://noc-msm-o.s3-ext.jc.rl.ac.uk/oceandatastore/ods-stac/oisst/oisst/oisst_v2.1_1991_2020_hobday_daily_climatology/oisst/oisst_v2.1_1991_2020_hobday_daily_climatology.json)
- [OceanDataStore 文档](https://noc-msm.github.io/OceanDataStore/OceanDataCatalog_obs_example/)
- Icechunk snapshot: `10PM3631NPNXBCH5SAN0`
- 使用变量：`tos_mean -> mean_sst`、`tos_p90 -> p90_sst`；不使用 31 日平滑的 `tos_p90_ma`

`scripts/build_hobday_climatology.py` 只请求当前活动分析格点所需的纬度/经度切片，生成 `point_id,day_of_year,mean_sst,p90_sst,baseline_years` CSV，并在写入前校验 173×366 行、坐标、NaN、`p90 >= mean` 和 SHA-256。生成物放在 `.local/climatology/`，不进入 Git。当前导入文件的 SHA-256 为 `1d743e6ee83285ce48efc58ba8cda00f016adb87e4d727f99707ee94896aa845`，数据库得到 `is_standard_30y=true`、63,318 条逐日统计。

2023-01-01 至 2026-01-07 的真实观测窗口上，173/173 个格点完成检测，0 个降级，生成 2,546 个事件；最长事件 201 天。窗口首日可能出现事件开始、窗口末日可能出现事件仍在持续，不能据此断言事件在窗口外也存在或已结束。事件、源快照、文件校验和与 API/reader 权限见 `docs/evidence/climatology-mhw.json`。

## 字段和质量处理

| 字段 | 含义与单位 | 处理 |
|---|---|---|
| `time` / `observed_on` | 日分析代表时间 / UTC 日期 | 时间不在请求内的端点匹配行不导入 |
| `latitude`, `longitude` | WGS84 网格中心，°N/°E | 校验请求边界；不是测站位置 |
| `sst` | 海表温度，°C | `NaN`、填充值与陆地掩膜不导入；有效范围 −3 至 45°C |
| `anom` / `anomaly` | NOAA 提供的海温异常，°C | 参考提供方 1971–2000 OI.v2 气候态；缺失保持 NULL；范围 −12 至 12°C |
| `quality_flag` | 本地处理标记 | `provider_analysis_range_checked` 仅代表范围校验，不是 NOAA 测站 QC 等级 |
| `source_id`, `import_run_id` | 产品来源和首次导入批次 | 唯一键 `(point_id, observed_on, source_id)`；重跑不覆盖原始来源 |

海域分组使用教学展示的粗略经纬度规则，描述保存在 `sea_areas.description`；不构成法定、精确海域边界，也不用于海洋空间归属判断。默认范围含邻近外海和其他沿岸海域，不能宣称完整代表中国近海。

## 预测方法与可解释评估

预测输出相对于**最后可用资料日期**的未来 1–3 日，不冒充当前日期实时预报。只使用最近连续的日序列；日期缺口前的样本不作为连续 lag，最近连续历史不足 270 日则任务失败并解释原因，不自动补齐。

候选模型是固定参数的 `HistGradientBoostingRegressor`，每个 horizon 独立预测相对当前 SST 的增量。特征为最近 14 日 SST、1/3/7 日变化、7 日均值与标准差、14 日均值及目标日年内周期 sin/cos。未来日历已知，未来海温从不进入特征。持久性基线把最后已知 SST 作为预测值。

时间顺序按 60% 初始训练、20% 验证、20% 最终测试划分。在验证与测试块中每 7 日选择一个 forecast origin，使用当时已经可见的历史扩展重训，标签日期严格不晚于该 origin；各块最后超出块边界的目标不计入。每个 horizon 仅根据验证 MAE 选 HGB 或持久性，相同则选持久性；最终测试不参与选择。为避免泄漏，scikit-learn 随机提前停止被关闭，未进行随机 train/test 切分。

每个 horizon 的验证/测试 MAE、RMSE、样本数、origin 日期范围、对基线的测试 MAE 技能分数，以及模型参数一起落入 `forecast_runs` JSONB。技能为负或模型不胜过持久性均如实返回。选择、区间校准和最终测试相互区分。最终预测模型在全部已知历史上重新训练。

一次预计算各 horizon 的因果特征行后，各滚动起点只取标签已可见的训练前缀；该优化通过“改变未来值不改变前缀”和与原训练矩阵逐元素相同的测试验证。拟合与预测限制为一个原生线程。本次 1096 日、三个 horizon 完整回测实际耗时 53.368 秒，重复优化前后的全部指标及预测值一致。29.125°N、123.125°E 示范格心各 horizon 测试均有 32 个起点：持久性 MAE 为 0.175313 / 0.385625 / 0.492813°C，选定 HGB 为 0.144945 / 0.349032 / 0.430153°C；名义 90% 区间实测覆盖率为 93.75% / 84.375% / 84.375%。这仅是一个示范格心的结果，不能当作全海域预测技能结论。

90% 名义区间使用选定方法在验证块的绝对预测残差次序统计量，半宽在进入测试块前固定；测试块报告实测覆盖率。时间序列相关性与分布变化意味着不具备独立交换性保证，不能声称严格 90% 未来覆盖，也不是物理海洋不确定性区间。方法用于课程统计预测演示，不能据此声称动力海洋预测能力。

## 预警与测试边界

规则支持 SST/提供方 anomaly 的 `>`、`>=`、`<`、`<=` 阈值。每次仅评估每个活跃网格最后可用的分析日，并把实际日期写入消息；同一规则、网格、日期唯一。重复执行不会重建或覆盖已确认告警，历史阈值、严重级别与确认信息保留。±2°C 等阈值只是规则示例，**不是基于多年逐日百分位与持续天数定义的海洋热浪检测**。

`backend/tests/test_science.py` 的生成数据均明确标记为 synthetic fixtures，仅用于隔离的 `ocean_sentinel_test` 外层回滚事务。测试覆盖范围/规模限制、陆地缺测、缓存损坏、未来泄漏、时间缺口、模型选择与区间测试隔离、导入幂等/失败原子性、告警去重和确认保留。测试通过不证明外部网络永远可用；真实下载和真实模型运行证据见主项目验证记录。
