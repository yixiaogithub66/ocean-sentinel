# 海温智测演示重设计：已亲眼核实的真实出版物参考

采集日期：2026-11-08。用途：课程项目演示的版式研究。这里的 Stripe 与 HadSST 图表是参考材料，不是 Ocean Sentinel 的数据、测试结果或项目截图。

## 参考一：Stripe 2024 Annual Letter

- 媒介：科技企业年度报告 / PDF 出版物，与演示提案共享标题、证据图、说明、来源的页面逻辑；不是拿网页导航结构套 deck。
- 官方入口：[Stripe’s 2024 annual letter](https://stripe.com/annual-updates/2024)
- 官方 PDF：[Stripe-annual-letter-2024-en-gb.pdf](https://assets.stripeassets.com/fzn2n1nzq965/2pt3yIHthraqR1KwXgr98U/cbec59afdec826fb322271a56626aa9a/Stripe-annual-letter-2024-en-gb.pdf)
- 本地原件：`stripe-annual-letter-2024.pdf`；原页面渲染：`stripe-2024-page-04.png`、`stripe-2024-page-06.png`。
- 参考板：`stripe-reference-board.jpg`，1600 × 1159；已用 `view_image` 亲眼查看。

三条可迁移规则（从真实页面观察后形成的演示适配规则）：

1. **把证据收成一个主模块。** 第 4 页是一列通栏：短标题 → 解释段 → 近九成页宽的主图 → 来源 → 解读。移到 16:9 演示时，把解释压为两行内，主图占页面约 55%–65%，来源紧贴主图下沿；不要给每段文字各套一张卡。
2. **重复项目用相同坐标与间距。** 第 6 页的六个小图严格采用三列 × 两行，列宽一致、标题左对齐、年份位置一致，六图共享一个浅底区域。可以迁移到“海区比较”或“验证结果”页：仅当项目存在真实可比结果时使用同尺度小图；不为没有数据的模块画假折线。
3. **让颜色承担语义。** 原稿大部分是白底、深灰蓝正文；图中主系列为紫色，比较系列才增加橙色，浅灰蓝只托住整组图。演示可改为海温主题的一个深青主色，比较项另用一色；标题/正文/来源用约 48/28/18 px 的三级关系，在 1920×1080 保持 deck 可读性，而不是照搬报告的小字号。

## 参考二：Our World in Data 海表温度科学图表出版物

- 媒介：独立科学图表出版物。它是单图叙事参考，与 Stripe 的多图报告模块形成结构区别。
- 官方页面：[Monthly sea surface temperature anomalies relative to the pre-industrial period](https://ourworldindata.org/grapher/sea-surface-temperature?tab=chart&country=~OWID_WRL&facet=none)
- 官方图片：[World selected, no facets PNG](https://ourworldindata.org/grapher/sea-surface-temperature.png?tab=chart&country=~OWID_WRL&facet=none)
- 本地原图：`owid-sea-surface-temperature-world.png`；另保留默认分面图 `owid-sea-surface-temperature.png`。
- 参考板：`owid-reference-board.jpg`，1600 × 1091；已用 `view_image` 亲眼查看。
- 数据边界：原图来源为 Met Office Hadley Centre HadSST；其 1861–1890 基准和 20 cm 口径不适用于本项目 NOAA OISST。只借版式；项目科学口径必须取项目实证。

三条可迁移规则：

1. **整页围绕一张图而不是分栏卡片。** 原图使用两行衬线标题、紧随其后的口径说明，主图占中间大部分面积，品牌位于右上角。演示可用“结论标题 + 一行日期/单位/数据口径 + 一张跨页宽大图”，保留标题与图的共同左边界；适合海温趋势或异常解读页。
2. **把标注放在所解释的线旁边。** 原图把 Average、Upper bound、Lower bound 直接标在右端；零值线为实线，其他水平刻度用轻虚线，纵向网格省略。迁移时让实测/预测/区间在末端有直接标签，用线型和深浅区分，减少观众在图例与曲线之间往返。
3. **把科学来源做成固定脚注区。** 主图下面按“Data source → Note → 发布者/许可”三行左对齐；图内不塞长注释。演示采用固定底部 80–100 px 的来源区，列数据源、覆盖日期、是否预报、基准期；这些标签应与图一起出现，避免把历史数据说成实时观测。

## 工具执行与替代路径

- 已阅读 `huashu-design/references/directions.md`，已执行 bundled Python 的 `ref_board.py --help`。
- 已实际尝试 `ref_board.py https://ourworldindata.org/grapher/sea-surface-temperature --out .../reference-board.jpg`；失败输出为“需要 Playwright”，bundled Python 没有 `playwright`。没有安装任何包，没有声称该脚本成功。
- bundled Node 自带 Playwright，但默认请求的 `chromium_headless_shell-1234` 不存在，第一次启动失败。
- 最终使用 **bundled Node + bundled Playwright + 已安装 Chrome channel** 截图。脚本：`capture_reference_boards.cjs`；退出码 0，三个参考板和 logo 校验板均已生成。
- Stripe 原 PDF 使用 bundled Python 自带 `pypdfium2` 原样渲染为 PNG；OWID 使用同一官方作品的 PNG 下载端点。随后由 Playwright 对本地来源图片生成参考板，不是伪造原作品页面。
- 已亲眼查看两个独立参考板、三个源页面截图与 `assets-board.png`。组合总板为 `reference-board.jpg`。
- 所有新增文件都在 `.local/deck-redesign/refs/`；没有读取 `.env`，没有调用任何语言模型服务，没有改项目源码，没有 Git 提交。
