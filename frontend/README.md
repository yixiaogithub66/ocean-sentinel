# 海温智测浏览器应用

React 19 + TypeScript + Vite；TanStack Query 管理服务器状态，React Router 管理页面，Apache ECharts 显示真实数据图表，Phosphor 提供统一 SVG 图标。Manrope 与代码用 Geist Mono 通过本地包提供，中文使用必要的系统字体回退；无远程字体或在线地图瓦片依赖。

```powershell
cd frontend
npm ci
npm run dev
```

浏览器访问 `http://127.0.0.1:5173/`。Vite 将同源 `/api` 代理到 `http://127.0.0.1:8000`。先按根目录说明启动 PostgreSQL、完成迁移并创建账户。登录令牌只保存在浏览器当前标签页的 sessionStorage。

```powershell
npm run typecheck
npm test
npm run build
```

`npm test` 包含明确标记的合成 HTTP 测试夹具，覆盖同源鉴权、会话过期、网络失败、验证错误、登录与空数据语义、查看者/分析员的按钮权限、DeepSeek 未配置时手动 SQL 仍可用，以及二维查询结果展示。它们不证明数据库、NOAA、DeepSeek 的外部连通性；真实集成证据记录在根目录验证文档。

## 页面与接口

| 路径            | 工作流程                                                                                |
| --------------- | --------------------------------------------------------------------------------------- |
| `/`             | 最新可用数据日期、温度与距平均值、真实网格空间分布、最近90日趋势、海域筛选与最近异常    |
| `/observations` | 海域/日期/网格检索、分页、CSV、网格目录与详情；管理员创建/启停网格                      |
| `/alerts`       | 状态/级别筛选、规则评估、异常确认；管理员创建/启停规则                                  |
| `/forecasts`    | 网格选择、1–3日预测、逐步长基线比较、时间切分、MAE/RMSE、经验区间及实际覆盖率、运行历史 |
| `/ai`           | DeepSeek自然语言查询、安全手动SQL、语义视图结构、实际结果、SQL与解释、查询历史          |
| `/sources`      | 产品文档、源登记、后台导入/自动轮询、任务错误、原始来源与校验记录                       |
| `/admin`        | 用户角色/状态/密码更新、操作审计、数据库实体计数/大小/真实索引                          |

所有权限最终由服务端执行，前端还提供明确的禁用状态。组件与科学指标类型分别位于 `src/components.tsx`、`src/forecast.ts`；API鉴权及错误边界集中在 `src/api.ts`。共享API以 `docs/api-contract.md` 为准。

## 地图来源

`public/data/land-110m.geojson` 来自 [Natural Earth vector repository](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_110m_land.geojson)，属于 [公共领域](https://www.naturalearthdata.com/about/terms-of-use/)。仅使用物理陆地轮廓，没有自行绘制行政边界；在图中按真实 WGS84 经纬度显示后台网格。底图加载失败时自动显示带经纬度轴的散点图。地图不代表实体测站分布。

## 布局与无障碍

设计规范位于 `design-system/ocean-sentinel/MASTER.md`。语义化控件与表格、可见键盘焦点、跳转主内容链接、模态框焦点约束、loading/error/empty状态、日期与来源标记、响应式侧栏和局部横向滚动表格均已实现；减少动态效果设置会停用非必要动画。生产构建图表分包较大（约220KiB gzip），适合本地工作空间使用。

2026-11-08界面优化统一命名字体与间距token、平坦表面、44px操作控件和骨架加载。移动导航支持焦点约束、Escape关闭与焦点恢复；真正发生横向滚动的表格提供手机提示和键盘焦点。无效路径显示品牌404并提供返回入口。

观测页支持逐项清除筛选，非法日期阻止请求和导出，CSV操作仅在观测记录页显示。问数页区分模型状态加载与未配置，示例仅填入不自动执行，请求期间阻止重复提交。预测页按实际任务状态反馈，失败任务不借用旧运行的成功指标；导入详情跟随最新轮询记录刷新。新增10项合成HTTP交互测试覆盖这些状态边界，真实页面验收另见`docs/evidence/ui-refinement.json`。
