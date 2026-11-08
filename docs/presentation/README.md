# 海温智测最新版系统开发演示稿

**当前推荐交付为视觉重构版（huashu-design）**：`海温智测-视觉重构版.html`、同名PPTX与PDF。重做了资料地图、界面特写、关系结构和预测图表；共10页，逐页渲染核验已完成。构建与核验说明见 `huashu-v2/README.md`。下面的“最新版系统开发”文件作为上一版保留。

按2026年秋数据库系统原理课程的新增汇报要求制作，共10页，面向教师独立阅读。采用深海青绿封面与白底正文，更新至7ff809d的应用界面，重点介绍系统实现、数据库工程与真实验收证据。原版“海温智测-应用系统开发”各文件保留；本页默认说明最新版。

## 文件

- `海温智测-最新版系统开发.html`：自包含HTML源稿，字体、图片、CSS与JavaScript均在文件内，可离线打开。
- `海温智测-最新版系统开发.audited.html`：转换审查副本；转换兼容修复只修改这一份。
- `海温智测-最新版系统开发.pptx`：16:9可编辑演示稿，附逐页备注和证据说明。字体嵌入；真实界面截图和抽象装饰为图像。
- `最新版内容与证据.md`：逐页内容、来源映射及答辩补充。
- `最新版设计说明.md`：三个技能的分工、用户委托的设计决策、HTML转换路径及事实审查记录。
- `最新版交付核验.json`：页数、可编辑文本、字体、备注与文件校验值。
- `最新版视觉审查.md`：HTML与PowerPoint渲染的逐页审查结论。

PPTX与转换中间文件不进入Git；源稿、生成脚本和核验说明保留在仓库。用户本机可直接取得PPTX交付文件。

## HTML操作

左右方向键、空格、Page Up / Page Down或触摸滑动切页。按E或悬停左上角进入文字编辑，按Ctrl+S导出修改后的HTML。页面使用1920×1080固定舞台等比缩放，手机保持16:9，不重新排列内容。

## 重建与转换

在项目根目录运行：

```powershell
python .\scripts\build_presentation_latest.py
python .\scripts\verify_presentation_latest.py
python "$env:USERPROFILE\.codex\skills\html-to-editable-pptx\convert.py" .\docs\presentation\海温智测-最新版系统开发.html --keep-screenshots
```

按照`html-to-pptx`技能完成逐页视觉审查。兼容修复改`audited.html`；局部修改可用`--only-slides`重跑，全局样式改变应全量重跑。确认无中高严重度问题后，补入备注、核验可编辑性：

```powershell
python .\scripts\finalize_presentation_latest.py
python "$env:USERPROFILE\.codex\skills\html-to-editable-pptx\convert.py" .\docs\presentation\海温智测-最新版系统开发.pptx --cleanup
```

生成脚本复用原版脚本中的基础HTML组件，依赖fontTools、Pillow与lxml；字体使用本机Noto Sans SC缓存。HTML验证脚本使用Playwright与Microsoft Edge。终稿脚本读取其验证记录 `.local/presentation-latest/html-verified/verification.json` 后核验文档包。原版重建仍使用 `build_presentation.py` 与 `finalize_presentation.py`。

本机已配置字体安装与逐页视觉审查；在另一台电脑首次转换时应按技能确认字体安装偏好。PPT渲染审查依赖PowerPoint或LibreOffice。审查过程文件依配置清理，审查结论与交付核验长期保留。

## 数据与报告边界

演示稿编制日期为2026-11-08。新版截图、26项前端测试、7页桌面/手机布局检查与手动安全SQL来自11月8日；95项后端测试、科学回测、模型联调、数据库性能和恢复实验引用10月26日记录。新截图不代表算法重新训练或外部模型重新调用。

数据是NOAA OISST v2.1网格分析，分析格心不是实体测站；当前资料覆盖2023—2025年。预测指标仅对应一个示范格心，索引性能数字仅对应指定查询与热缓存条件。未实现的增量更新、独立任务队列与更多格心外部验证单独列为后续方向。
