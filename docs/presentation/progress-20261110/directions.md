# 六候选与三组样稿

当前为设计探索，未有用户选择。三组各两页：封面与产品/角色页，同一事实集合。

## 六个候选

1. **理性产品出版 / Josef Müller-Brockmann式信息秩序**：从不对称网格和字体层级出发；不是模仿某件作品。巨幅真实UI占右侧，左侧项目名与范围，白/墨/海洋青。主角是可运行产品；大胆处是界面跨入留白。作为A，frontend-slides的Swiss Modern安全选项作排印参考。
2. **深海技术简报 / Muriel Cooper式复杂信息分层**：主次阅读路径分离，深蓝底、骨白文字、古金真实时间曲线；借分层思维，不宣称作者参与。具体视觉来自frontend-slides Signal预览卡；中文用Noto Serif SC/Noto Sans SC补足。作为B（bold模板）。
3. **科学年报 / ECMWF Annual Report 2024**：官方PDF已下载并查看封面、时间进展页、图表页。借大图主证据、窄侧注、明显的图注对应关系；不使用报告的科学数据或图片冒充项目资料。参考板在.local/progress-deck-20261110/refs。保留为备选。
4. **证据版面 / Stripe 2024 Annual Letter**：官方入口已核实，既有原件第4/6页参考板已重新查看。借一张主图和贴近的说明、重复信息同坐标；不用其数据。保留为备选，避免与上一版图册方向过近。
5. **工程剖面 / 秒数轮盘PPT13“Diagrammatic Minimalism”**：本轮S=12，12%20+1=13。已看样张。资料—数据库—应用三层关系形成一幅母图；白底、墨黑和海洋青，全部拓扑均有代码依据。作为C（custom wildcard），不照搬样张同心圆。
6. **海洋研究册 / 秒数轮盘East1“吕敬人书籍设计”**：12%12+1=1，已看样张。中文衬线、偏心版心、旁注，真实90日曲线做跨页主图。不做纸张肌理/装订仿真，明确降级为平面版心。保留为备选。

## 三个完整方向

- A：白底产品出版。产品截图为主，标题无衬线，对齐明确；优先快速看懂“系统做到了什么”。
- B：深海技术简报。深蓝封面、骨白内页，中文衬线与实际数据曲线；更沉稳，突出研究气质。
- C：工程剖面图解。以真实系统关系组织画面，几何、标签与截图配合；适合讲清数据库课程的技术落点。

三套form分别来自产品界面、连续时间资料、数据处理关系。无装饰伪数据；无物理测站暗示。

## 出处

- ECMWF年报官方入口：https://www.ecmwf.int/en/publications/annual-reports
- ECMWF 2024 PDF：https://www.ecmwf.int/sites/default/files/elibrary/062025/81665-annual-report-2024.pdf
- Stripe官方入口：https://stripe.com/annual-updates/2024
- 字体/配色模板：本机frontend-slides的STYLE_PRESETS.md及bold-template-pack/templates/signal/preview.md。

ref_board.py依赖未安装的Python Playwright，本轮用bundled PDFium渲染官方原PDF并直接看图；不声称ref_board.py运行成功。参考不进入本次系统数据证据。
