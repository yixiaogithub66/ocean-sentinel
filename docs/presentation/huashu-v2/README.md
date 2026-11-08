# 海温智测：视觉重构版

用户否定上一版视觉后，按huashu-design重做10页。采用真实中国近海资料图册方向：海温地图、界面特写、关系结构、真实预测曲线与证据页面交替；旧版文件全部保留。

2026-11-09按用户确认的去AI味方案修订了8个文本框（1处罗列、7处分号），并同步更新HTML/PPT/PDF。其余文字、图片、备注、对象位置和尺寸均未改动。前后文案、逐项规则、复测与标记对照见 `文案检查-2026-11-09/前后对比报告.md`。

## 交付

- 上级目录 `海温智测-视觉重构版.html`：单文件离线版，页面与字体、图片内嵌；初始为整稿概览，点击进入演示，方向键/空格翻页，Escape返回概览，刷新保留位置。
- 上级目录同名 `.pptx`：10页、16:9；正文、指标、架构和关系节点/线条可编辑，附每页备注。真实界面、地图、科学曲线与logo作为图像保留。
- 上级目录同名 `.pdf`：10页矢量阅读版，正文可搜索。
- 本目录 `index.html` 与 `slides/`：独立HTML页面及技能原生概览外壳，便于维护与逐页导出。
- `design-demos/`：六候选缩略图与三组各两页代表稿；方向决策依据见 `direction-approved.md`，未伪造用户新确认。

## 验证

`html-verification.json`记录10页概览、翻页、刷新恢复、Escape、桌面/手机缩放和离线零请求。`pdf-verification.json`核对10页PDF与源稿逐行文本。`delivery-verification.json`记录191个可编辑文本框、4个字体部件、10页备注以及最终校验值。

逐页PowerPoint对照：1—9页首轮通过；第10页三项结论的全角空格在PPT中收缩，已只修改转换副本，拆为三个独立文本框，并增量重渲第10页复核通过。添加备注前后10页可见slide XML完全不变。

HTML设计检查已覆盖全部10页；修正第4页关系标签对比度并删去重复主键标签后，最终无红灯或模板装饰告警。6/7页补充了完整1096日回测划分说明与截图裁切边界。图中比例、日期和数值均来自真实资料及既有实验，未新跑模型或预测。

## 复现

从项目根目录运行：

```powershell
python scripts/build_huashu_deck.py       # 六候选和三组代表页
python scripts/build_huashu_deck.py --full
```

构建复用已有Python字体子集工具链，需Pillow、fontTools、lxml及本机缓存的Noto Sans SC/Serif SC字体。图片、数据、logo已固化在shared；图标来源、事实和方向记录均在本目录。独立页面及概览/缩略图是可重建产物，不进入Git；便携HTML与构建源保留。

截图验证使用bundled Node的Playwright，`OCEAN_NODE_MODULES`指向load_workspace_dependencies返回的node_modules，调用 `scripts/verify_huashu_html.mjs --full` 与 `scripts/verify_huashu_portable.mjs`。PDF使用 `scripts/export_huashu_pdf.mjs --slides docs/presentation/huashu-v2/slides --out docs/presentation/海温智测-视觉重构版.pdf`，这是技能导出脚本的环境适配副本，仅调整依赖解析和Windows文件URL。

PPT继续使用用户指定的html-to-pptx：

```powershell
python "$env:USERPROFILE/.codex/skills/html-to-editable-pptx/convert.py" .local/deck-redesign/海温智测-视觉重构版.html --out docs/presentation/海温智测-视觉重构版.pptx --keep-screenshots
```

转换器保留audited工作副本，修复只改该副本。本次第10页兼容修改已保留在上级目录 `海温智测-视觉重构版.audited.html`。审查后运行 `scripts/finalize_huashu_deck.py` 添加备注并核验，再按本机cleanup配置清理转换工作物。

资料图与曲线是11月8日只读提取的既有科学事实；26前端测试来自11月8日，95后端测试、科学回测与数据库实验来自10月26日。详见product-facts.md与notes.json。
