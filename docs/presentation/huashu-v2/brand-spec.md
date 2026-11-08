# 真实品牌与核心素材

海温智测采用现有frontend/public/favicon.svg和App.tsx的Waves标志，不重画虚构logo。UI采用docs/media/latest/真实截图，原始采集日2026-11-08。

主视觉用真实NOAA格心温度与frontend/public/data/land-110m.geojson（Natural Earth 1:110m公共领域陆地轮廓），不展示政治边界。配色从冷暖海温的关系推导：纸白/浅冰蓝承载海图，深海蓝承载文字，蓝色表征工程事实，青色历史序列、橙色预测。色彩不是额外数据维度时不伪造编码。

涉及的技术品牌取得实际官方logo，已逐项查看：PostgreSQL（官方wiki）、Python（python.org）、React（react.dev实际内联SVG）、FastAPI（官方文档PNG）、DeepSeek（官方GitHub）、NOAA（nhc.noaa.gov）。原始资产及逐个URL见.local/deck-redesign/refs/assets/asset-sources.md。仅适量用于说明技术/资料来源，保留比例和原色，不暗示这些机构背书项目。

字体沿用已合法缓存的Noto Sans SC开源字体，并按实际文本重新子集嵌入。字体处理与PPT转换复用本机此前已验证的现有Python工具链；其余技能探测、参考、截图使用bundled runtime。无新增依赖安装。
