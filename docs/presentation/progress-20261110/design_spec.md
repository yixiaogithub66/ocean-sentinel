<!-- ppt-master-schema: design-spec/v1 -->
# Ocean Sentinel November Progress - Design Spec

## I. Project Information

| Item | Value |
| --- | --- |
| Project Name | Ocean Sentinel November Progress |
| Canvas Format | banner 1920 × 1080 |
| Page Count | 10 |
| Primary Language | zh-CN |
| Target Audience | 课程教师，独立阅读 |
| Communication Intent | 以系统开发为主，末页呈现前沿调研进展 |
| Desired Audience Outcome | 理解已实现功能、数据库设计和证据范围 |
| Core Message / Ask / Action | 真实资料驱动的应用已贯通，成果有可复查依据 |
| Delivery Context | 约10页课程进展汇报，11月15日23:59前提交 |
| Artifact Afterlife | 离线阅读、教师评阅与后续修改 |
| Reading Mode | text |
| Content Strategy | 依据当前实现与已有证据；保留验证日期与样本口径 |
| Design Style | 用户选定 B：深海技术简报 |
| AI Image Acquisition Path | not applicable |
| Generation Mode | continuous |
| Spec Refinement | disabled |
| Speaker Notes | enabled — workflow default |
| Custom Animations | disabled — workflow default |
| Narration Audio | disabled — workflow default |
| Created Date | 2026-11-10 |

本次遵从用户指定 HTML → html-to-pptx 链路。ppt-master 用于内容策划与规范锁定；SVG 专用限制与 SVG 导出检查不适用，不声称完成这些检查。

## II. Canvas Specification

| Property | Value |
| --- | --- |
| Format | banner |
| Dimensions | 1920 × 1080 |
| viewBox | `0 0 1920 1080` |
| Margins | 约90px；页脚40px；原图页例外 |
| Content Area | 90,54 至 1834,1040 |

## III. Visual Theme

### Theme Style

- **Mode**: custom
- **Mode Behavior**: 先展示产品与数据基础，再说明数据库工程、分析安全与验证证据。
- **Visual style**: custom
- **Visual Style Behavior**: 用户 B 样稿的深蓝骨白交替、衬线标题、金色真实数据线及细线分隔；保持版式节奏，使用原始截图。
- **Theme**: 深海技术简报
- **Tone**: 克制、清晰、可读

### Color Scheme

| Role | HEX | Purpose |
| --- | --- | --- |
| Background | #1C2644 | 深色主页面 |
| Secondary background | #F0ECE3 | 浅色阅读页 |
| Primary | #1C2644 | 浅底主文字 |
| Accent | #C8A870 | 关键数字与真实时序 |
| Body text | #E2DCD0 | 深底正文 |
| Secondary text | #5A6270 | 浅底图注 |
| Dark secondary text | #C2C7D0 | 深底图注 |
| Divider | #CAC4B4 | 浅底分隔线 |

## IV. Typography System

### Font Plan

| Role | Character (Reference) | Primary | English if non-English | Fallback tail |
| --- | --- | --- | --- | --- |
| Title | 中文衬线，编辑式标题 | Noto Serif SC | Noto Serif SC | serif |
| Body | 中文无衬线，阅读优先 | Noto Sans SC | Noto Sans SC | sans-serif |

- **Title stack**: Noto Serif SC, serif
- **Body stack**: Noto Sans SC, sans-serif

### Font Size Hierarchy

| Role | Size | Usage |
| --- | --- | --- |
| Title | 76px | 页面标题 |
| Body | 30px | 解释与要点 |
| Caption | 24px | 资料、日期与注释 |
| Section | 36px | 页内分组标题 |

## V. Layout Principles

- **Grid system**: 固定16:9舞台，按叙事对象采用曲线、地理图、三组关系、流程、证据对照和收束页。
- **Spacing anchors**: page margin 96px; block gap 40px; column gutter 80px; corner radius 0px; body leading 48px.
- 两页已选样稿作为视觉语法；章节页不机械复用同一布局。末页为完整原图。

## VI. Icon Usage Specification

- **Primary bundled library**: none
- **Brand-logo library**: none

| Icon Path | Suitable Scenarios |
| --- | --- |

## VIII. Image Resource List

| Filename | Dimensions | Ratio | Purpose | Type | Image pattern | Crop Policy | Acquire Via | Status | Reference | text_policy | page_role |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dashboard.png | 1440×1752 | portrait | 当前产品界面 | Screenshot | 聚焦核心海域总览区 | adaptive | user | Ready | docs/media/latest | preserve | product |
| query-result.png | 1440×1540 | portrait | 真实查询结果 | Screenshot | 聚焦SQL和计数结果 | adaptive | user | Ready | docs/media/latest | preserve | evidence |
| research-progress-original.png | 1265×716 | 1.767 | 前沿调研情况 | Screenshot | 整页等比呈现 | no-crop | user | Ready | 用户第二张图 | preserve verbatim | closing |

## IX. Content Outline

### Part 1: 应用系统开发

#### Slide 01 - 系统开发进展
- **Audience move**: 不熟悉项目 → 理解应用目标与资料规模
- **Relationships**: 公开资料支持监测与分析，规模和真实时序共同说明数据基础。
- **Title**: 海温智测
- **Core message**: 面向真实海温资料的本地监测与分析系统。
- **Content**: 189608条；173格心；1096日；90日真实海温曲线。
- **Visualization**: sst-history，自定义真实时序曲线。
- **Native-ready**: sst-history=yes

#### Slide 02 - 产品与角色
- **Audience move**: 只知目标 → 认识七页业务和三类用户
- **Relationships**: viewer、analyst、admin具有不同的权限边界。
- **Title**: 查看、分析与管理，各有位置。
- **Core message**: 七页业务已经贯通。
- **Content**: 真实总览截图；查看、分析、管理三类工作。
- **Images**: dashboard.png

#### Slide 03 - 真实资料
- **Audience move**: 知道规模 → 理解资料来源和格心含义
- **Relationships**: 日尺度网格按8格取样，173个海洋格心覆盖1096日。
- **Title**: 真实资料，是所有分析的起点。
- **Core message**: NOAA分析网格不等于实体测站。
- **Content**: OISST v2.1，0.25°原始分辨率，2°取样；最新日空间分布。
- **Visualization**: cell-map，自定义地理图，真实坐标和海温映射。
- **Native-ready**: cell-map=no

#### Slide 04 - 架构与数据库
- **Audience move**: 认识界面 → 理解关系存储设计
- **Relationships**: 来源到导入到观测；规则或模型到派生结果；账户到审计。
- **Title**: 数据库连接资料、分析与责任。
- **Core message**: PostgreSQL为权威存储。
- **Content**: React、FastAPI、PostgreSQL；12表、5视图、2触发器；约束与索引。

#### Slide 05 - 导入与完整性
- **Audience move**: 知道数据存在 → 理解可靠导入机制
- **Relationships**: 获取、校验、原子入库、派生审计依次完成。
- **Title**: 资料可追溯，重复导入不增量。
- **Core message**: 重复日实测新增0条。
- **Content**: 173有效重复、97缺测跳过；270候选位置；约99.005秒首次三年导入。

#### Slide 06 - 异常与预测
- **Audience move**: 了解分析功能 → 认识预测协议及样本边界
- **Relationships**: 验证集选模型和区间，独立测试集比较HGB与持久性。
- **Title**: 发现异常，也说明预测的依据。
- **Core message**: 提供1至3日统计预测及可对照证据。
- **Content**: 阈值告警；60/20/20；每7日扩窗；单格心各32测试起点。
- **Visualization**: forecast-history，自定义曲线与区间；horizon-mae，自定义三行对照表。
- **Native-ready**: forecast-history=yes; horizon-mae=yes

#### Slide 07 - 智能问数
- **Audience move**: 认为模型可直接查库 → 理解分层执行边界
- **Relationships**: 候选SQL须先经校验，再以只读角色执行并留下审计。
- **Title**: 智能问数，先经过可检查的边界。
- **Core message**: 模型输出没有绕过应用和数据库的权限。
- **Content**: 5视图、AST/CTE、ocean_reader、5秒、500行；真实SQL计数截图。
- **Images**: query-result.png

#### Slide 08 - 验证与性能
- **Audience move**: 听到功能声明 → 看见具体证据与测量条件
- **Relationships**: 新前端检查与历史后端证据日期不同；性能值限定于本机负载。
- **Title**: 可验证的进展，分别标明证据日期。
- **Core message**: 测试、真实服务与数据库实验有明确范围。
- **Content**: 11月8日前端26；10月26日后端95；索引0.076ms对照68.662ms；接口p95 192.03ms。

#### Slide 09 - 当前进展与下一步
- **Audience move**: 看完实现细节 → 把握当前成果和后续重点
- **Relationships**: 已实现数据、分析权限和界面交付；扩大回测和更新资料属于未来工作。
- **Title**: 核心应用已贯通，下一步扩大验证。
- **Core message**: 已完成与待办分开呈现。
- **Content**: 数据库、分析安全、界面交付已完成；扩大样本、资料更新和发布复验待开展。

### Part 2: 前沿调研

#### Slide 10 - 前沿调研原图
- **Audience move**: 系统进展 → 了解用户提供的调研进展
- **Relationships**: 用户原图完整呈现调研模块与已完成内容。
- **Composition (binding)**: 原图等比完整放置，保留图内页码11。
- **Title**: RAG前沿调研中期进展（原图）
- **Core message**: 直接展示用户提供材料。
- **Content**: 图内30页初稿和53参考文献等原始内容。
- **Images**: research-progress-original.png

## X. Speaker Notes Requirements

- **Generation**: enabled
- **Filename**: speaker-notes.json（HTML工作流），逐页注入PPTX备注
- **Content**: 事实出处、原始精度、验证日期、方法边界；不把用户原图内容冒充已独立核验。
- **Total duration**: 教师独立阅读，无固定时长；口头说明约8—10分钟
- **Notes style**: formal
- **Presentation purpose**: 以系统开发为主，末页呈现前沿调研进展
