# 11月进展汇报 · B 深海技术简报

本目录是新一轮进展汇报，旧版本保留。目标10页，最后一页原样嵌入用户提供的RAG进展图片。

用户看过三组真实两页方案后回复 **“B”**，现已完成完整10页HTML、PPTX、PDF。确认记录见 `direction-approved.md`，内容与样稿保留可追溯。

## 交付

- `../海温智测-11月进展汇报.pptx`：163个非空可编辑文本框，10页讲解备注，4份字体子集。截图、曲线与海岸线作为图像；末页PNG原始字节已核验一致。
- `../海温智测-11月进展汇报.html`：单文件离线演示，字体和素材内嵌。
- `../海温智测-11月进展汇报.audited.html`：针对PPT转换修复图层与裁切的副本，文字内容与源稿一致。
- `../海温智测-11月进展汇报.pdf`：10页16:9，前9页文字可搜索，末页为原图。
- `slides/index.html`：huashu原生概览外壳与10个独立页面。

## 设计探索存档

- A：`design-demos/dir-1.html`，白底产品出版。
- B：`design-demos/dir-2.html`，深海技术简报（推荐）。
- C：`design-demos/dir-3.html`，工程剖面图解。
- `design-demos/thumbs.html`：六候选，另三个可选方向也保留。
- 各方向的`dir-N/index.html`是huashu原生两页概览外壳。

每份HTML均为离线自包含、固定1920×1080。方向键/空格切换，E进入编辑，Ctrl+S导出，播放位置和文字编辑保存在localStorage。

## 核验

使用bundled Node/Playwright实际渲染完整10页：文字越界0、文本框重叠0、图片失败0、脚本错误0、外部HTTP请求0。390×844视口无页面溢出；键盘切换、刷新恢复、编辑检查通过。

html-to-pptx实际转换并由PowerPoint COM渲染10页。首轮发现封面透明曲线占满画布、长截图裁切错误，均在audited副本局部修复。第二轮全量逐页核对无待处理HIGH/MID项。最终PPT再次实际渲染全部10页。逐页文字与HTML比较无缺字，10页备注已加入，备注写入未改变可见XML/素材/字体。PDF实际渲染10页，前9页逐行文字一致。

证据见 `verification/`；三方案阶段的检查见 `preview-verification.json`。按本机cleanup=clean移除转换缓存，保留精简报告与最终截图。指定gpt-6.1-sol/ultra子代理返回Bad Request，未产出审查意见；本轮由主代理直接逐页核对，未声称独立子代理成功。

huashu通用lint已实际运行，未宣称全通过：它把透明隐藏的外壳按钮、原生概览小字和22px来源图注纳入正文检查，并以黑色外层底色计算部分浅底页对比度。正式HTML按钮已增至16px，独立页隐藏重复控件；来源图注≥22px，实际浅底对比度另行检查。中点连接用于技术栈/实体分组，1—4编号表达有顺序的导入步骤。

ppt-master的 `design_spec.md` 与 `spec_lock.md` 结构校验通过，SVG目录空为用户指定HTML链路的预期提示；未声称运行SVG专属导出检查。fontTools沿用已有工具链。

## 内容与复现

10月26日数据导入、后端与科学/数据库验证，11月8日最新界面和前端检查，11月10日材料复核，分别标明日期。本次未重新导入、训练或调用外部模型，也未修改应用业务代码。详细来源与方法边界见 `speaker-notes.json` 和PPT备注。

主要脚本：`scripts/build_progress_deck.py`、`verify_progress_deck.mjs`、`repair_progress_conversion.mjs`、`finalize_progress_deck.py`、`render_progress_ppt_final.py`、`verify_progress_pdf.py`。先构建HTML，使用html-to-pptx转换，在audited副本修复后重转，最后补备注/原图并核验。浏览器工具使用bundled Node与OCEAN_NODE_MODULES；PDF工具使用bundled Python。

原图`assets/research-progress-original.png`完整复制；页面自带的“11”按原图保留。没有重绘或去字。
