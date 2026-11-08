# 事实与来源

私有本地产品的存在性与版本，以仓库、已运行API、真实截图和既有验收记录为准，不在公开网络编造产品官网。界面基线7ff809d。11月8日仅只读提取既有格心、时序和预测，没有重新训练模型或调用外部AI。

NOAA官方核实：[OISST产品页](https://www.ncei.noaa.gov/products/optimum-interpolation-sst)说明v2.1为每日0.25°全球网格分析，融合多平台观测。项目抽样stride=8，展示间距2°；这个抽样与本地覆盖来自项目science.json，不把官方全球覆盖当成本项目导入范围。

189608条、173格心、2023—2025连续1096日：docs/evidence/science.json。最新日173格心与格心140真实序列：.local/deck-redesign/assets/latest-cells.json、example-series.json。既有run_id=3预测：example-forecasts.json，创建于2026-10-26，资料截至2025-12-31。

26前端测试和7页桌面/手机检查：docs/evidence/ui-refinement.json，2026-11-08。95后端测试、数据库安全/性能/恢复与外部模型联调：docs/verification.md及对应evidence文件，2026-10-26。各页分别标注。
