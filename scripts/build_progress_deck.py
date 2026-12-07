"""Author the selected B design using verified local project evidence."""
from __future__ import annotations
import base64
import html
import json
import re
from pathlib import Path
import build_progress_previews as p

ROOT=p.ROOT; OUT=p.OUT; A=p.ASSET
NAVY='#1c2644'; CREAM='#f0ece3'; GOLD='#c8a870'; MUTED='#5a6270'; DM='#c2c7d0'; BORDER='#cac4b4'
T=p.txt; R=p.rect; L=p.line
TITLE='海温智测-11月进展汇报'

def head(title,dark=False,subtitle=None):
    s=p.brand(dark)+T(90,141,1740,title,76,CREAM if dark else NAVY,700,True,1.35)
    if subtitle:s+=T(98,265,1720,subtitle,31,DM if dark else MUTED)
    return s

def foot(text,dark=False):return T(98,1006,1720,text,22,DM if dark else MUTED)

def crop(path,x,y,w,h,box,alt):
    sx,sy,sw,sh=box; k=min(w/sw,h/sh)
    return f'<div class="screenshot" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"><img alt="{alt}" src="{p.data_uri(path)}" style="position:absolute;width:{1440*k}px;max-width:none;max-height:none;left:{-sx*k}px;top:{-sy*k}px"></div>'

def svg(body,x,y,w,h,alt):
    raw=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{body}</svg>'
    return f'<img class="media" alt="{alt}" src="data:image/svg+xml;base64,{base64.b64encode(raw.encode()).decode()}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'

def data_page():
    b=head('真实资料，是所有分析的起点。',False,'NOAA OISST v2.1 · 日尺度 0.25° 网格分析资料')
    x,y,w,h=142,377,900,550
    # Geographic coastlines and gridded values; no fabricated station positions.
    lon0,lon1,lat0,lat1=105,140,5,43
    px=lambda lon:(lon-lon0)/(lon1-lon0)*w
    py=lambda lat:(lat1-lat)/(lat1-lat0)*h
    geo=json.loads((A/'land-110m.geojson').read_text(encoding='utf-8'))
    paths=[]
    for feature in geo['features']:
        geom=feature['geometry']; polys=geom['coordinates'] if geom['type']=='MultiPolygon' else [geom['coordinates']]
        for poly in polys:
            ring=poly[0]
            if not any(95<a<150 and -5<c<50 for a,c,*_ in ring):continue
            d='M'+' L'.join(f'{px(a):.2f},{py(c):.2f}' for a,c,*_ in ring)+'Z'
            paths.append(f'<path d="{d}" fill="#dfd8c9" stroke="#bdb8ad" stroke-width="1.2"/>')
    b+=R(x,y,w,h,'#e8e6de')
    b+=svg('<defs><clipPath id="clip"><rect width="900" height="550"/></clipPath></defs><g clip-path="url(#clip)">'+''.join(paths)+'</g>',x,y,w,h,'Natural Earth海岸线，仅作地理定位')
    for lon in (110,120,130,140):b+=L(x+px(lon),y,1,'#c5c5bd',h)+T(x+px(lon)-48,y+h+16,102,f'{lon}°E',23,MUTED)
    for lat in (10,20,30,40):b+=L(x,y+py(lat),w,'#c5c5bd',1)+T(70,y+py(lat)-17,68,f'{lat}°N',23,MUTED)
    points=json.loads((A/'latest-cells.json').read_text(encoding='utf-8-sig'))['points']
    def color(v):
        t=max(0,min(1,(v-5)/25)); aa=(54,94,138);zz=(193,143,72)
        return '#'+''.join(f'{round(aa[i]+(zz[i]-aa[i])*t):02x}' for i in range(3))
    for r in points:b+=R(x+px(r['longitude'])-5,y+py(r['latitude'])-5,10,10,color(r['sst']),radius=5)
    b+=T(1150,349,650,'173 个海洋分析格心',43,NAVY,700,True)
    b+=T(1154,430,660,'原始网格每 8 格取样一次，间隔 2°；\n图中每个点对应一个分析单元。',30,MUTED,lh=1.7)
    b+=L(1154,566,650,BORDER)
    b+=T(1150,602,650,'2023—2025',63,NAVY,400,True)
    b+=T(1154,701,650,'连续 1,096 日 · 共 189,608 条记录\n资料末日为 2025-12-31。',30,MUTED,lh=1.7)
    b+=T(1154,841,650,'分析格心 ≠ 实体测站',34,NAVY,700)
    for i,v in enumerate((5,10,15,20,25,30)):
        xx=1154+i*100;b+=R(xx,927,76,13,color(v))+T(xx,949,96,'≤5' if v==5 else str(v),22,MUTED)
    b+=T(1761,939,70,'°C',24,MUTED)
    return b+foot('图：2025-12-31 格心海温（经纬度示意）；海岸线：Natural Earth。资料证据：2026-10-26。')

def architecture_page():
    b=head('数据库连接资料、分析与责任。',True,'本地 React 工作台 → FastAPI 服务 → PostgreSQL 权威存储')
    b+=T(98,354,400,'12 张关系表',60,GOLD,400,True)+T(546,374,560,'5 个科学语义视图',39,CREAM,700,True)+T(1228,374,580,'2 个一致性触发器',39,CREAM,700,True)
    # Three native object groups express the real relation chains.
    b+=L(100,477,1715,'#495570',1)
    groups=[(100,'资料与观测','sea_areas · monitoring_points\ndata_sources · import_runs\nobservations','海域 → 格心 → 观测\n来源与批次保留追溯关系'),(690,'分析与派生','alert_rules · alerts\nforecast_runs · forecasts','规则 → 告警\n训练运行 → 逐日预测'),(1280,'身份与审计','users\nquery_logs · audit_logs','账户 → 角色与操作\n查询与管理行为留痕')]
    for x,title,names,desc in groups:
        b+=T(x,516,535,title,41,CREAM,700,True)
        b+=T(x,610,540,names,28,DM,lh=1.85)
        b+=L(x,802,500,'#495570',1)+T(x,835,535,desc,29,CREAM,lh=1.65)
    return b+foot('Alembic 显式建库；外键、CHECK / UNIQUE、事务与复合索引协同约束。观测与预测分表保存。',True)

def import_page():
    b=head('资料可追溯，重复导入不增量。',False,'下载、校验、写入与告警派生，纳入同一条可检查的数据链。')
    b+=L(120,496,1640,BORDER,3)
    for x,n,title,detail in [(98,'01','取得资料','公开 NOAA NetCDF\n记录来源与时间范围'),(542,'02','校验与取样','过滤陆地和缺测\n校验字段与坐标'),(986,'03','原子入库','业务唯一键去重\n失败则回滚本次写入'),(1430,'04','派生与审计','生成阈值告警\n保存导入批次与证据')]:
        b+=R(x,373,76,76,NAVY)+T(x+13,380,64,n,37,CREAM,400,True)
        b+=T(x,536,410,title,41,NAVY,700,True)+T(x,620,414,detail,29,MUTED,lh=1.75)
    b+=L(98,770,1715,BORDER)
    b+=T(98,818,160,'0',126,NAVY,400,True,1.0)+T(292,848,490,'条新增记录\n同一天重复导入实测',31,NAVY,lh=1.65)
    b+=T(890,820,890,'173 条有效资料被识别为重复\n97 个陆地 / 缺测位置被跳过',33,NAVY,lh=1.85)
    return b+foot('2026-10-26 实测：重复日共 270 个候选格心，270 项跳过；首次三年资料导入耗时约 99.005 秒。')

def forecast_chart():
    rows=json.loads((A/'example-series.json').read_text(encoding='utf-8-sig'))['items'][-30:]
    pred=[r for r in json.loads((A/'example-forecasts.json').read_text(encoding='utf-8-sig'))['items'] if r['run_id']==3]
    x,y,w,h=160,410,940,360; px=lambda i:x+i*w/32; py=lambda v:y+h-(v-18)/8*h
    b=''
    for v in (18,20,22,24,26):b+=L(x,py(v),w,'#43516c',1)+T(100,py(v)-17,56,str(v),22,DM)
    points=' '.join(f'{px(i)-x:.2f},{py(r["sst"])-y:.2f}' for i,r in enumerate(rows))
    observed=f'<polyline points="{points}" fill="none" stroke="{GOLD}" stroke-width="4"/>'
    predpoints=[(29,rows[-1]['sst'])]+[(30+i,r['predicted_sst']) for i,r in enumerate(pred)]
    forecast=' '.join(f'{px(i)-x:.2f},{py(v)-y:.2f}' for i,v in predpoints)
    bounds=[(30+i,r['upper_bound']) for i,r in enumerate(pred)]+[(30+i,r['lower_bound']) for i,r in reversed(list(enumerate(pred)))]
    band=' '.join(f'{px(i)-x:.2f},{py(v)-y:.2f}' for i,v in bounds)
    b+=svg(f'<polygon points="{band}" fill="#7686a7" fill-opacity="0.42"/>'+observed+f'<polyline points="{forecast}" fill="none" stroke="#f0ece3" stroke-width="4" stroke-dasharray="8 6"/>',x,y,w,h,'真实近30日海温及历史起点3日统计预测')
    for xx,label,ww in [(x,'12-02',130),(px(15),'12-17',130),(px(29)-60,'12-31',100),(px(32)-10,'01-03',108)]:b+=T(xx,793,ww,label,22,DM)
    b+=L(160,876,46,GOLD,4)+T(224,855,300,'真实资料',25,CREAM)
    b+=L(500,876,46,CREAM,4)+T(565,855,550,'预测及名义 90% 区间',25,CREAM)
    return b

def analysis_page():
    b=head('发现异常，也说明预测的依据。',True,'阈值规则产生并管理告警；预测提供 1—3 日统计外推及持久性基线。')
    b+=T(102,345,1000,'示范格心 29.125°N，123.125°E · °C',27,DM)+forecast_chart()
    b+=T(1230,353,600,'留出测试集 MAE / °C',34,CREAM,700,True)
    for x,label,w in [(1230,'预测步长',170),(1445,'模型',160),(1650,'基线',170)]:b+=T(x,430,w,label,27,DM)
    for y,h,m,a in [(504,'1 日','0.145','0.175'),(583,'2 日','0.349','0.386'),(662,'3 日','0.430','0.493')]:
        b+=L(1228,y-12,580,'#43516c',1)+T(1230,y,170,h,33,CREAM)+T(1445,y,170,m,33,GOLD)+T(1650,y,170,a,33,CREAM)
    b+=T(1230,773,580,'按时间 60% / 20% / 20% 划分\n每 7 日滚动起点，逐次扩窗重训\n模型与区间仅用验证集选择',27,DM,lh=1.75)
    b+=T(100,931,1715,'预测起点为资料末日 2025-12-31；表中为单格心、各 32 个测试起点的结果。',26,CREAM)
    return b+foot('2026-10-26 证据；模型：HGB 增量回归。1/2/3 日测试区间覆盖率：93.75% / 84.38% / 84.38%。',True)

def sql_page():
    b=head('智能问数，先经过可检查的边界。',False,'DeepSeek 生成候选 SQL；应用校验通过后，数据库以独立只读角色执行。')
    # Real SQL result crop, including original 2026-11-08 count.
    b+=crop(ROOT/'docs/media/latest/query-result.png',98,375,930,539,(304,986,776,450),'2026年11月8日手动安全SQL返回189608条记录的真实界面')
    b+=T(100,947,920,'真实操作：安全 SQL 统计已入库观测总量',25,MUTED)
    for y,num,title,detail in [(373,'1','限制可见结构','仅开放 5 个科学语义视图'),(516,'2','校验候选 SQL','AST、CTE 作用域与函数白名单'),(659,'3','限定执行权限','ocean_reader + 只读事务'),(802,'4','控制资源并记录','5 秒超时、500 行上限、查询审计')]:
        b+=T(1130,y,64,num,49,'#9b7841',400,True)+T(1225,y+3,600,title,35,NAVY,700,True)
        b+=T(1225,y+64,600,detail,27,MUTED)
    return b+foot('截图：2026-11-08 手动 SQL；DeepSeek 成功联调证据：2026-10-26。未配置密钥时明确报错，手动 SQL 可用。')

def verification_page():
    b=head('可验证的进展，分别标明证据日期。',False,'功能检查、真实数据库和性能实验，共同说明当前实现。')
    b+=R(98,363,815,278,NAVY)+T(136,386,745,'2026-11-08 · 最新前端',30,DM)
    b+=T(132,449,220,'26',106,GOLD,400,True,1.1)+T(386,481,475,'项测试通过\n类型检查与生产构建通过',29,CREAM,lh=1.8)
    b+=T(136,586,720,'七页桌面 / 手机检查；安全 SQL 计数 189,608。',24,CREAM)
    b+=T(1026,378,780,'2026-10-26 · 后端与真实服务',31,MUTED)
    b+=T(1020,452,230,'95',106,NAVY,400,True,1.1)+T(1272,486,520,'项后端测试通过\n导入、科学协议、SQL 安全',29,NAVY,lh=1.8)
    b+=T(1028,587,770,'另有真实 DeepSeek 联调与数据库恢复验证。',25,MUTED)
    b+=L(98,701,1715,BORDER)
    b+=T(100,741,760,'索引查询：0.076 ms',48,NAVY,700,True)
    b+=T(104,828,780,'单格心最近 90 日查询，7 次预热运行；\n关闭索引访问的对照为 68.662 ms。',29,MUTED,lh=1.7)
    b+=T(1022,741,780,'接口 p95：192.03 ms',48,NAVY,700,True)
    b+=T(1028,828,780,'20 次鉴权请求、4 线程；中位数 88.76 ms。\n恢复后行数、日期范围与海温校验和一致。',29,MUTED,lh=1.7)
    return b+foot('性能数据均来自 2026-10-26 的本机特定负载；不外推为部署环境指标。2026-11-10 本轮仅复核材料。')

def progress_page():
    b=head('核心应用已贯通，下一步扩大验证。',True,'截至本次材料整理，系统开发已形成可运行、可检查、可讲解的完整链路。')
    b+=T(101,374,430,'已完成',54,GOLD,400,True)
    for y,title,detail in [(470,'真实资料与数据库','三年资料入库；约束、索引、迁移与恢复证据齐备。'),(618,'分析与权限','监测、告警、短期预测和安全问数；三类角色边界。'),(766,'界面与交付','七页中文界面及响应式检查；报告、演示与运行说明。')]:
        b+=T(104,y,620,title,36,CREAM,700,True)+T(104,y+65,915,detail,28,DM)
    b+=L(1096,378,1,'#495570',522)
    b+=T(1207,374,590,'接下来',54,CREAM,400,True)
    b+=T(1210,484,600,'扩大回测覆盖',36,CREAM,700,True)+T(1210,550,600,'增加格心与季节的基线对照，\n检查区间覆盖率是否稳定。',28,DM,lh=1.7)
    b+=T(1210,700,600,'更新资料与发布复验',36,CREAM,700,True)+T(1210,766,600,'扩展至更新日期并复验全链路；\n同步批量导入口径与回归脚本。',28,DM,lh=1.7)
    return b+foot('“接下来”属于待办，不计入本次已完成功能。下一页为用户提供的前沿调研进展原图。',True)

NOTES=[
'项目以公开真实海洋资料为基础，围绕 PostgreSQL 组织监测、异常、预测与自然语言 SQL。此处规模源于 2026-10-26 已保存导入证据；并非本次重新导入。海温曲线来自 example-series.json 的真实 90 日资料。',
'七个业务页为海域总览、观测数据、异常监测、海温预测、智能问数、数据管理、系统管理。三种角色是 viewer、analyst、admin，权限由 FastAPI 服务端校验。截图采集于 2026-11-08，保留界面上的历史资料日与过期提示。',
'NOAA OISST v2.1 是融合分析资料，网格中心不能称为实体测站。本项目以 stride=8 从 0.25° 网格抽取约 2° 间隔格心，173 个海洋格心乘以 1096 日为 189608 条。海岸线使用已有 Natural Earth 110m 资源，仅作定位。',
'12 张表准确对应 models.py 与数据库设计文档。五个语义视图是 v_observations、v_latest_observations、v_area_daily、v_alerts、v_forecasts。两个触发器保护告警关联观测与预测关联运行的一致性。图中将真实实体按用途分组，不宣称是完整实体关系图。',
'导入保留原始来源和运行证据。重复导入测试中，173 条有效资料重复，97 个位置缺测或陆地，合计 270 项跳过，新增 0。三年导入约 99.005 秒为已有本地测试记录，不代表网络和机器变化后的耗时。',
'预测为单格心历史统计外推，不是当前业务天气预报。HGB 预测相对起点海温的增量，使用 14 日滞后特征；连续尾段至少 270 日。时间划分为训练、验证、测试 60/20/20，测试目标日期严格留出，逐次扩窗。每一 horizon 仅以验证 MAE 选择 HGB 或持久性，区间也只使用验证残差。模型各日 MAE 原值为 .144945/.349032/.430153；持久性 .175313/.385625/.492813。不能将单格心结果推广为全海域。',
'DeepSeek 负责生成 SQL 和解释有限结果样本，执行权限掌握在应用与数据库。应用使用显式五视图白名单、AST 与 CTE 作用域检查、函数限制、独立 ocean_reader、只读事务、5000ms 超时、500 行上限和第 501 行截断哨兵；解释阶段最多抽样 30 行。截图为 2026-11-08 手动安全 SQL，不能冒充本次模型调用。真实 DeepSeek 成功证据在 2026-10-26。',
'此页区分新前端检查和历史后端证据。95 项后端测试和真实服务、科学协议检查来自 2026-10-26；26 项前端测试、类型检查与构建及七页桌面手机截图来自 2026-11-08。2026-11-10 本次未重新调用外部模型或训练。数据库索引对照为特定查询 7 次预热运行，HTTP 压测只有 20 次请求、4 线程，不能当生产 SLA。恢复后 189608 行、日期范围和 SST 校验和 5014662.7687 一致。',
'已完成项依据当前实现与已有证据。后续多格心、多季节验证与更新资料属于计划。材料复核还发现 README 三年 UI 导入口径与接口 731 天上限，以及旧回归脚本选择器需要对齐；本次演示制作不修改应用实现。',
'本页按用户要求直接采用提供的 RAG 前沿调研进展原图，完整等比放置，不重绘、不修改其内容，也保留图片原有页码 11。图内 30 页调研初稿与 53 条参考文献为用户提供的信息，本轮未重新核验相关文献。'
]
LABELS=['系统开发进展','产品与角色','真实资料','架构与数据库','导入与完整性','异常与预测','智能问数','验证与性能','当前进展与下一步','前沿调研原图']

def main():
    OUT.mkdir(exist_ok=True);slides=OUT/'slides';slides.mkdir(exist_ok=True)
    bodies=[p.b_cover(),p.b_product(),data_page(),architecture_page(),import_page(),analysis_page(),sql_page(),verification_page(),progress_page(),p.img(OUT/'assets/research-progress-original.png',0,0,1920,1080,'用户提供的RAG前沿调研中期进展原图')]
    colors=[NAVY,CREAM,CREAM,NAVY,CREAM,NAVY,CREAM,CREAM,NAVY,'#ffffff']
    chars=html.unescape(re.sub('<[^>]+>','',''.join(bodies)))+'上一页下一页编辑保存HTML0123456789 /'
    fonts=p.font_css(chars)
    html_text=p.deck(bodies,colors,TITLE,fonts,'ocean-progress-20261110-final')
    html_text=html_text.replace('</style>',".deck-controls button{font:inherit}.edit-toggle{font:16px 'Noto Sans SC'}@media print{.edit-hotzone,.edit-toggle{display:none!important}}\n</style>")
    (ROOT/'docs/presentation'/f'{TITLE}.html').write_text(html_text,encoding='utf-8')
    (OUT/'speaker-notes.json').write_text(json.dumps([{'page':i+1,'title':LABELS[i],'notes':n} for i,n in enumerate(NOTES)],ensure_ascii=False,indent=2),encoding='utf-8')
    manifest=[]
    for i,(body,bg,label) in enumerate(zip(bodies,colors,LABELS,strict=True),1):
        filename=f'{i:02}.html'
        single=p.deck([body],[bg],label,fonts,f'ocean-progress-page-{i}').replace('</style>',f'body,.deck-viewport{{background:{bg}}}.deck-controls,.edit-toggle,.edit-hotzone{{display:none!important}}</style>')
        (slides/filename).write_text(single,encoding='utf-8');manifest.append({'file':filename,'label':label})
    shell=(p.HD/'assets/deck_index.html').read_text(encoding='utf-8')
    shell=re.sub(r'window.DECK_MANIFEST = \[.*?\];','window.DECK_MANIFEST = '+json.dumps(manifest,ensure_ascii=False)+';',shell,flags=re.S).replace("// window.DECK_OVERVIEW = 'grid';","window.DECK_OVERVIEW = 'grid';")
    (slides/'index.html').write_text(shell,encoding='utf-8')
    print(f'Authored {len(bodies)} pages: {TITLE}.html')

if __name__=='__main__':main()
