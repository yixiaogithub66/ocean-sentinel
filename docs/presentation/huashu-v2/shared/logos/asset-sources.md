# 官方 logo 来源与核实

采集日期：2026-11-08。以下六项均已成功取得，并在 `../assets-board.png` 中亲眼查看；未按项目配色重绘图形。

| 资产 | 文件 | 实际官方来源 | 说明 |
|---|---|---|---|
| PostgreSQL | `postgresql.svg` | [PostgreSQL wiki SVG](https://wiki.postgresql.org/images/a/a4/PostgreSQL_logo.3colors.svg)；[官方 logo 页](https://wiki.postgresql.org/wiki/Logo) | 官方三色 Slonik，大象形状与原色保留。 |
| Python | `python.svg` | [python.org generic SVG](https://www.python.org/static/community_logos/python-logo-generic.svg) | 含 Python 字样的官方锁定组合。 |
| React | `react.svg` | [react.dev 官方首页](https://react.dev) 内联 SVG，选择器 `svg[viewBox="-10.5 -9.45 21 18.9"]` | 初试 GitHub 猜测路径得到 404；已改为从官网实际 SVG 提取，保留几何，移除依赖站点 CSS 的 class，并将官网当前计算色 `rgb(8,126,164)` 固定写入 style。不是自行描绘。 |
| FastAPI | `fastapi.png` | [官方文档 logo-teal.png](https://fastapi.tiangolo.com/img/logo-margin/logo-teal.png) | 原 PNG，保持比例。 |
| DeepSeek | `deepseek.svg` | [DeepSeek-LLM 官方 GitHub 文件](https://github.com/deepseek-ai/DeepSeek-LLM/blob/main/images/logo.svg)；[raw SVG](https://raw.githubusercontent.com/deepseek-ai/DeepSeek-LLM/main/images/logo.svg) | 原 SVG，蓝紫鲸与文字保留。 |
| NOAA | `noaa.svg` | [NOAA National Hurricane Center SVG](https://www.nhc.noaa.gov/assets/images/NOAA_logo.svg)；[官方 emblem 说明](https://www.noaa.gov/office-of-communication/about-noaa-emblem-and-logo) | 含机构与美国商务部环形文字的完整版本。演示中作为数据来源标识使用，保持原色、比例和环形文字。 |

机器可读来源、字节数及初次失败信息保存在 `sources.json`。资产校验板以等高容器展示，因此 logo 本身宽高比不同；实际文件比例未修改。
