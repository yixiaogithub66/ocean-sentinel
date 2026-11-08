# 海温智测应用开发演示稿

按2026年秋数据库系统原理课程的新增汇报要求制作，共10页，面向教师独立阅读。采用深海青绿封面与白底正文，重点介绍系统实现、数据库工程与真实验收证据。

## 文件

- `海温智测-应用系统开发.html`：自包含HTML源稿，字体、图片、CSS与JavaScript均在文件内，可离线打开。
- `海温智测-应用系统开发.audited.html`：转换审查副本；转换兼容修复只修改这一份。
- `海温智测-应用系统开发.pptx`：16:9可编辑演示稿，附逐页备注和证据说明。字体嵌入；真实界面截图和抽象装饰为图像。
- `内容与证据.md`：内容主线、来源映射及答辩补充。
- `交付核验.json`：页数、可编辑文本、字体、备注与文件校验值。
- `视觉审查.md`：HTML与PowerPoint渲染的人工检查结论。

PPTX与转换中间文件不进入Git；源稿、生成脚本和核验说明保留在仓库。用户本机可直接取得PPTX交付文件。

## HTML操作

左右方向键、空格、Page Up / Page Down或触摸滑动切页。按E或悬停左上角进入文字编辑，按Ctrl+S导出修改后的HTML。页面使用1920×1080固定舞台等比缩放，手机保持16:9，不重新排列内容。

## 重建与转换

在项目根目录运行：

```powershell
python .\scripts\build_presentation.py
python "$env:USERPROFILE\.codex\skills\html-to-editable-pptx\convert.py" .\docs\presentation\海温智测-应用系统开发.html --keep-screenshots
```

按照`html-to-pptx`技能完成逐页视觉审查。兼容修复改`audited.html`；局部修改可用`--only-slides`重跑，全局样式改变应全量重跑。确认无中高严重度问题后，补入备注、核验可编辑性：

```powershell
python .\scripts\finalize_presentation.py
python "$env:USERPROFILE\.codex\skills\html-to-editable-pptx\convert.py" .\docs\presentation\海温智测-应用系统开发.pptx --cleanup
```

本机已配置字体安装与逐页视觉审查；在另一台电脑首次转换时应按技能确认字体安装偏好。PPT渲染审查依赖PowerPoint或LibreOffice。

## 数据与报告边界

演示稿编制日期为2026-11-08，使用的应用验收记录为2026-10-26。历史界面截图和测试数字不代表本次重新运行测试。数据是NOAA OISST v2.1网格分析，分析格心不是实体测站；当前资料覆盖2023—2025年。预测指标仅对应一个示范格心，索引性能数字仅对应指定查询与热缓存条件。
