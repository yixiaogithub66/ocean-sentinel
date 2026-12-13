# 海温智测演示材料

**当前推荐交付为期末答辩版**：`海温智测-期末答辩.pptx`、`海温智测-期末答辩.pdf`与`期末答辩-讲稿.md`。共12页，16:9，使用最终空卷E2E、真实DeepSeek调用和2026-12-07浏览器截图；生成脚本为`scripts/build_final_defense.py`，媒体来源见`docs/media/final/README.md`。核验记录见`docs/evidence/final-defense.json`。

## 期末答辩文件

- `海温智测-期末答辩.pptx`：12页可编辑PPTX，含逐页讲解备注；按仓库约定不进入Git。
- `海温智测-期末答辩.pdf`：由PowerPoint导出的交付副本，进入Git。
- `期末答辩-讲稿.md`：与12页备注同步的答辩讲稿，建议8–10分钟。
- `docs/evidence/final-defense.json`：页数、备注、哈希和实机渲染检查。

重建命令：

```powershell
uv run --with python-pptx --with pillow python scripts/build_final_defense.py
```

然后用PowerPoint或LibreOffice将PPTX导出为同名PDF。

## 历史演示稿

**历史推荐版为视觉重构版（huashu-design）**：`海温智测-视觉重构版.html`、同名PPTX与PDF。重做了资料地图、界面特写、关系结构和预测图表；共10页，逐页渲染核验已完成。构建与核验说明见 `huashu-v2/README.md`。下面的“最新版系统开发”文件作为上一版保留。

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

期末答辩稿编制日期为2026-12-13。最终空卷E2E、七页桌面/390px浏览器回归和真实DeepSeek调用分别引用2026-12-07的保存证据；历史索引对照保留2026-10-26日期。新旧材料都区分实际运行与历史实验，不把截图当作重新训练或外部模型重新调用的证明。

数据是NOAA OISST v2.1网格分析，分析格心不是实体测站；当前资料覆盖2023-01-01至2026-01-07，共190,819条观测、1,103日。全海域MAE是173个完成格点的未加权均值，索引性能数字仅对应指定查询与热缓存条件。架构页中API同步执行热浪检测与阈值评估，独立worker处理导入、增量、预测和回测。课程报告个人信息栏仍需提交者补齐班级、指导教师并完成演示录像。
