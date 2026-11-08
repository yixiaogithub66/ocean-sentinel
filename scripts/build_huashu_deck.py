"""Ocean Sentinel visual redesign: factual assets, independent pages, portable deck.

Build demos first, then the complete deck with --full. Original deliverables stay.
"""
from __future__ import annotations
import argparse
import base64
import html
import json
import re
import sys
from pathlib import Path
from io import BytesIO
from PIL import Image
from build_presentation_latest import font_face
from fontTools.ttLib import TTFont
from fontTools import subset
import os

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/presentation/huashu-v2'
ASSETS = OUT / 'shared/assets'
LOGOS = OUT / 'shared/logos'
INK, BLUE, TEAL, ORANGE = '#142c47', '#235be7', '#087e89', '#d66235'
LIGHT, MUTED, RULE = '#eff5fa', '#52677b', '#cbd8e4'
PAGES = []
TID = 0

def t(x,y,w,value,size=32,color=INK,weight=400,lh=1.5,align='left'):
    global TID
    TID += 1
    return f'<p class="{"caption" if size<24 else "body-copy"}" data-edit-id="v{TID:04d}" style="left:{x}px;top:{y}px;width:{w}px;font-size:{size}px;font-weight:{weight};line-height:{lh};color:{color};text-align:{align}">{html.escape(str(value))}</p>'

def r(x,y,w,h,fill=LIGHT,border='',radius=0,z=0):
    return f'<div class="shape" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{fill};border:{"1px solid "+border if border else "none"};border-radius:{radius}px;z-index:{z}"></div>'

def ln(x,y,w,h=2,c=RULE): return r(x,y,w,h,c)

def pic(path,x,y,w,h,crop=None):
    path=Path(path)
    if path.suffix=='.svg':
        data=path.read_bytes(); mime='image/svg+xml'
    else:
        im=Image.open(path).convert('RGB')
        if crop: im=im.crop(crop)
        buf=BytesIO();im.save(buf,format='PNG',optimize=True);data=buf.getvalue();mime='image/png'
    return f'<img alt="{html.escape(path.stem)}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px" src="data:{mime};base64,{base64.b64encode(data).decode()}">'

def mark(dark=False):
    return pic(ASSETS/'favicon.svg',88,56,38,38)+t(142,52,380,'海温智测',24,'#eef5ff' if dark else INK,700)

def foot(value,dark=False): return t(88,1014,1744,value,20,'#b8c9dd' if dark else MUTED)

def page(title,body,note,bg='#ffffff'):
    PAGES.append(dict(title=title,body=body,note=note,bg=bg))

CSS='''*{box-sizing:border-box}html,body{margin:0;background:#fff}body{font-family:'Noto Sans SC',sans-serif}section.slide{position:relative;width:1920px;height:1080px;overflow:hidden;background:#fff}p{position:absolute;margin:0;white-space:pre-line;z-index:2;font-family:'Noto Sans SC',sans-serif;font-variant-numeric:tabular-nums}p.serif{font-family:'Noto Serif SC',serif}div.shape{position:absolute;z-index:0}img{position:absolute;object-fit:contain;z-index:1}svg{position:absolute;z-index:1}aside{display:none}@page{size:1920px 1080px;margin:0}'''

def atlas():
    data=json.loads((ASSETS/'latest-cells.json').read_text(encoding='utf-8-sig'))
    land=json.loads((ASSETS/'land-110m.geojson').read_text(encoding='utf-8-sig'))
    def xy(lon,lat): return ((lon-100)*22,(42-lat)*24)
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="960" viewBox="0 0 900 960"><defs><clipPath id="c"><rect width="900" height="960" rx="0"/></clipPath></defs><g clip-path="url(#c)"><rect width="900" height="960" fill="#edf6fc"/>']
    for lon in range(100,141,5):
        x,_=xy(lon,0);svg.append(f'<path d="M{x} 0V960" stroke="#d4e1ec" stroke-width="1"/>')
    for lat in range(0,46,5):
        _,y=xy(0,lat);svg.append(f'<path d="M0 {y}H900" stroke="#d4e1ec" stroke-width="1"/>')
    for f in land['features']:
        geom=f['geometry'];polys=geom['coordinates'] if geom['type']=='MultiPolygon' else [geom['coordinates']]
        for poly in polys:
            if not any(95<=q[0]<=145 and -2<=q[1]<=48 for q in poly[0]): continue
            d=' '.join(('M' if i==0 else 'L')+f'{xy(*q)[0]:.2f},{xy(*q)[1]:.2f}' for i,q in enumerate(poly[0]))+'Z'
            svg.append(f'<path d="{d}" fill="#dbe7ee" stroke="#b4c8d9" stroke-width="1.1"/>')
    stops=[(35,84,164),(65,164,193),(184,216,203),(246,210,127),(233,117,75)]
    for p in data['points']:
        v=max(0,min(3.999,(p['sst']-2)/28*4));i=int(v);a=v-i
        col='#'+''.join(f'{round(stops[i][j]*(1-a)+stops[i+1][j]*a):02x}' for j in range(3))
        x,y=xy(p['longitude'],p['latitude'])
        svg.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="10" fill="{col}" stroke="#ffffff" stroke-width="1.5"/>')
    svg.append('</g></svg>');dest=ASSETS/'ocean-atlas.svg';dest.write_text(''.join(svg),encoding='utf-8');return dest

def cover_a():
    b=r(0,0,1920,1080,'#f6f9fc')+pic(atlas(),870,0,1013,1080)
    b+=mark()+t(88,200,750,'海温智测',138,INK,700,1.2)
    b+=t(96,395,680,'让海洋的变化\n成为可追溯的数据。',55,INK,500,1.4)
    b+=t(96,594,640,'海表温度监测、异常分析、统计预测\n与自然语言SQL查询系统',31,MUTED,400,1.7)
    b+=t(90,766,700,'189,608',112,BLUE,700,1.15)+t(100,902,650,'条真实海温记录，连接173个海洋分析格心',26,MUTED)
    b+=r(914,201,356,109,'#ffffff',z=2)+t(936,213,315,'2025-12-31',30,INK,700)+t(936,261,315,'最新资料日，不是实时测量',20,MUTED)
    b+=t(934,71,100,'2°C',22,INK)+t(1185,71,100,'30°C',22,INK,align='right')
    for i in range(28):
        stops=[(35,84,164),(65,164,193),(184,216,203),(246,210,127),(233,117,75)];v=min(3.999,i/27*4);j=int(v);a=v-j
        col='#'+''.join(f'{round(stops[j][k]*(1-a)+stops[j+1][k]*a):02x}' for k in range(3));b+=r(934+i*12,117,12,14,col,z=2)
    b+=foot('数据库系统原理课程设计　2026年秋　｜　NOAA OISST v2.1网格分析资料')
    return b

def product_a():
    b=r(0,0,1920,1080,'#f0f5fa')+mark()
    b+=t(88,148,480,'七个页面，\n贯通分析。',78,INK,700,1.25)
    b+=t(92,400,465,'查看者',31,BLUE,700)+t(92,455,465,'筛选海域与日期，\n查看时序并导出资料。',30,MUTED,400,1.6)
    b+=t(92,605,465,'分析者',31,BLUE,700)+t(92,660,465,'确认异常、运行预测，\n以自然语言或SQL问数。',30,MUTED,400,1.6)
    b+=t(92,810,465,'管理员',31,BLUE,700)+t(92,865,465,'维护资料、用户与规则，\n管理操作进入审计记录。',30,MUTED,400,1.6)
    b+=r(585,131,1240,830,'#fff','',18)
    b+=pic(ROOT/'docs/media/latest/dashboard.png',610,155,1190,781,(265,100,1440,870))
    b+=foot('真实系统界面：2026-11-08　｜　总览、观测、异常、预测、问数、数据管理、系统管理')
    return b

def cover_b():
    b=r(0,0,1920,1080,'#174fe0')+mark(True)
    b+=t(85,210,1040,'海温\n智测',212,'#fff',700,1.15)
    b+=t(980,210,790,'189,608',134,'#d4f1ff',700,1.1)+t(994,380,750,'真实记录，组织成可查询的海洋。',36,'#fff')
    b+=pic(ROOT/'docs/media/latest/dashboard.png',984,510,830,456,(304,306,1408,913))
    b+=t(100,849,790,'数据库系统原理课程设计\n监测、异常、预测与安全问数',34,'#fff',400,1.7)
    return b

def product_b():
    b=r(0,0,1920,1080,'#101c31')+mark(True)+t(88,132,1744,'界面从用户任务出发。',92,'#fff',700)
    b+=pic(ROOT/'docs/media/latest/dashboard.png',88,320,1330,690,(265,100,1440,710))
    b+=t(1490,338,340,'查看资料',42,'#7fdadc',700)+t(1490,420,340,'观测筛选\n时序与CSV',30,'#d0dcee')
    b+=t(1490,588,340,'完成分析',42,'#7fdadc',700)+t(1490,670,340,'异常与预测\n自然语言问数',30,'#d0dcee')
    b+=t(1490,838,340,'保留依据',42,'#7fdadc',700)+t(1490,920,340,'来源与运行记录',30,'#d0dcee')
    return b

def cover_c():
    b=r(0,0,1920,1080,'#fff5e7')+t(88,70,1744,'海温智测',92,'#612c21',700)
    b+=t(90,230,1740,'让每一次分析，都能回到数据。',76,'#612c21',700)
    b+=pic(ROOT/'docs/media/latest/query-result.png',88,390,1110,641,(304,986,1080,1434))
    b+=t(1300,430,540,'189,608',88,'#b94b2d',700)+t(1305,573,520,'条真实海温记录',34,'#612c21')
    b+=t(1305,706,520,'173个分析格心\n1,096日历史资料',36,'#612c21',400,1.8)
    b+=t(1305,925,520,'数据库系统原理课程设计',27,'#612c21')
    return b.replace('class="','class="serif ')

def product_c():
    b=t(88,70,1744,'一套角色权限，覆盖查看、分析与管理。',78,INK,700)
    b+=pic(ROOT/'docs/media/latest/dashboard.png',88,230,1288,714,(265,100,1440,751))
    b+=t(1450,260,375,'查看者',40,TEAL,700)+t(1450,330,375,'筛选、时序、导出',28,MUTED)
    b+=t(1450,490,375,'分析者',40,TEAL,700)+t(1450,560,375,'预警、预测、问数',28,MUTED)
    b+=t(1450,720,375,'管理员',40,TEAL,700)+t(1450,790,375,'资料、用户、规则',28,MUTED)
    b+=foot('2026-11-08真实界面。API统一校验角色，管理操作保留审计记录。')
    return b.replace('class="','class="serif ')

def document(body,title,fonts,bg='#fff',note=''):
    fill=re.match(r'<div class="[^"]*shape"[^>]*width:1920px;height:1080px;background:([^;]+)',body)
    if fill: bg=fill[1]
    return f'<!doctype html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title><style>{fonts}{CSS}</style></head><body style="background:{bg}"><section class="slide" style="background:{bg}">{body}<aside class="speaker-notes">{html.escape(note)}</aside></section></body></html>'

def serif_fonts(chars):
    faces=[]
    for weight in (400,700):
        font=TTFont(Path(os.environ['LOCALAPPDATA'])/f'html-to-pptx/fonts/NotoSerifSC-w{weight}.ttf',recalcTimestamp=False)
        opt=subset.Options();opt.flavor='woff2';s=subset.Subsetter(options=opt);s.populate(text=chars);s.subset(font);font.flavor='woff2'
        buf=BytesIO();font.save(buf)
        faces.append("@font-face{font-family:'Noto Serif SC';font-weight:"+str(weight)+";src:url(data:font/woff2;base64,"+base64.b64encode(buf.getvalue()).decode()+") format('woff2')}")
    return ''.join(faces)

def shell(manifest,title):
    template=(Path.home()/'.codex/skills/huashu-design/assets/deck_index.html').read_text(encoding='utf-8')
    template=re.sub(r'window.DECK_MANIFEST = \[.*?\];', 'window.DECK_MANIFEST = '+json.dumps(manifest,ensure_ascii=False)+';',template,flags=re.S)
    template=template.replace('Deck · Multi-file Slide Index',title).replace("// window.DECK_OVERVIEW = 'grid';", "window.DECK_OVERVIEW = 'grid';")
    return template.replace('</style>', 'body[data-ov="grid"][data-mode="overview"]{background:#e5edf5}#ov-grid{background:#e5edf5}</style>')

def demos():
    variants=[('中国近海资料图册',cover_a(),product_a()),('系统工程发布',cover_b(),product_b()),('系统实证报告',cover_c(),product_c())]
    # Six real candidates, two from each source logic. Additional candidates stay thumbnails.
    book=r(0,0,1920,1080,'#142c47')+t(110,110,740,'海温智测',132,'#fff',700)+t(115,360,720,'观测事实\n分析运行\n访问审计',75,'#c9e6f2',400,1.7)+pic(atlas(),1010,0,900,960)+t(115,920,700,'数据库系统原理课程设计',30,'#fff')
    extra=[('Giorgia Lupi：数据成为主视觉',variants[0][1]),('Irma Boom：层次与书页节奏',book),
           ('Stripe年度报告：大幅产品证据',variants[1][1]),('OWID：单图科学叙事',variants[2][1]),
           ('轮盘15：断言与证据',product_c()),('轮盘东亚3：研究书衣',r(0,0,1920,1080,'#d9dfd6')+t(130,130,330,'海\n温\n智\n测',150,INK,700,1.25)+pic(atlas(),830,80,900,960)+t(510,180,230,'中国近海\n资料图册',55,INK,400,1.7))]
    chars=''.join(re.sub('<[^>]+>','',a+b) for _,a,b in variants)+''.join(v for _,v in extra)
    fonts=font_face(400,html.unescape(chars))+font_face(700,html.unescape(chars))+serif_fonts(html.unescape(chars))
    root=OUT/'design-demos';root.mkdir(parents=True,exist_ok=True)
    for n,(title,a,b) in enumerate(variants,1):
        folder=root/f'dir-{n}';folder.mkdir(exist_ok=True)
        for i,body in enumerate((a,b),1): (folder/f'{i:02d}.html').write_text(document(body,title,fonts),encoding='utf-8')
        (folder/'index.html').write_text(shell([{'file':f'{i:02d}.html','label':title} for i in (1,2)],title),encoding='utf-8')
    for i,(title,body) in enumerate(extra,1): (root/f'candidate-{i}.html').write_text(document(body,title,fonts),encoding='utf-8')
    thumbs=''.join(f'<figure><iframe src="candidate-{i}.html"></iframe><figcaption>{i}　{html.escape(title)}</figcaption></figure>' for i,(title,_) in enumerate(extra,1))
    (root/'thumbs.html').write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>六个设计候选</title><style>body{margin:0;background:#e5edf5;padding:40px;font-family:Microsoft YaHei;display:grid;grid-template-columns:repeat(3,480px);gap:32px}figure{margin:0;width:480px;height:314px;position:relative}iframe{border:0;width:1920px;height:1080px;transform:scale(.25);transform-origin:top left;background:white}figcaption{position:absolute;top:282px;font-size:18px;color:#142c47}</style>'+thumbs+'</html>',encoding='utf-8')
    print('Built six thumbnails and three two-page design directions.')

def full():
    from huashu_structure_pages import build_structure_pages
    page('海温智测',cover_a(),'2026-11-08视觉重构。地图逐点绘制自本机PostgreSQL最新资料日2025-12-31的173个真实格心，颜色连续映射2至30°C。陆地轮廓Natural Earth 1:110m。来源NOAA OISST v2.1，分析格心并非实体测站。覆盖2023—2025连续1096日，189608条观测；资料规模见docs/evidence/science.json。')
    page('用户任务',product_a(),'截图来自2026-11-08真实系统，仅裁切等比缩放。七页面：总览、观测、异常、预测、问数、数据管理、系统管理。角色viewer/analyst/admin在后端验证。CSV使用当前筛选、受导出行数限制。来源docs/media/latest/dashboard.png、docs/api-contract.md、docs/evidence/ui-refinement.json。')
    PAGES.extend(build_structure_pages(sys.modules[__name__]))
    page('预测与验证',forecast_page(),'示范格心140：29.125N123.125E。图展示2025-12-02至12-31真实序列及已保存run_id=3的2026-01-01至03预测；经验区间来自验证集残差校准。未重新训练模型。历史回测为2026-10-26，时序60/20/20拆分，三步长测试MAE均值模型0.308043°C、持续性0.35125°C，仅此格心。选择failed运行不显示旧运行指标，HTTP请求错误可以保留先前历史运行。阈值预警不是长期海洋热浪识别。来源docs/evidence/science.json、.local/deck-redesign/assets/example-series.json和example-forecasts.json。')
    page('安全问数',security_page(),'SQL生成阶段提供5个安全视图结构与资料末日，解释阶段可提供问题、SQL、列名、最多30行受限科学结果。绝不发送凭据或用户表。AST校验引用、嵌套作用域、函数与语句类型；ocean_reader独立角色仅视图SELECT，执行只读事务、5秒语句超时、最多500行。自然语言与manual SQL共用校验链。11月8日截图为手动SQL，COUNT=189608；10月26日校园DeepSeek真实模型联调另见campus-api-direct.json。query-security.json角色探针用户表访问42501、写入25006。')
    page('查询性能',performance_page(),'来源docs/evidence/query-benchmark.json，2026-10-26实验。189608行真实资料，单格心point_id=1，observed_on>=2025-10-03，按日期排序；7次热缓存正常计划执行中位0.076ms，对照68.662ms为事务内禁用索引访问。正常计划Bitmap Index Scan→Bitmap Heap Scan→Sort。仅对应此查询、此数据规模和实验条件，不是全系统响应时间或通用加速比例。')
    page('工程验证',evidence_page(),'最新UI基线7ff809d，2026-11-08 26项前端测试通过，使用合成HTTP夹具。TypeScript/生产构建通过；实际Edge在1440×1000及390×844检查7页，页面级横溢和脚本报错0，导航焦点约束/Escape/恢复通过。95项后端测试、索引/认证接口/恢复实验来自2026-10-26。备份恢复独立临时库核对189608行、日期、SST总和5014662.7687。新界面检查并非新一次全栈验收。来源docs/evidence/ui-refinement.json、docs/verification.md、docs/evidence/backup-restore.json。')
    page('交付与边界',closing_page(),'已交付本地应用、数据库迁移与SQL、真实资料导入、安全问数、分析运行记录、课程报告与证据。本次重构HTML/PPT/PDF文档不改变系统实现和实验记录。局限：2023—2025历史资料，本地单API进程，预测证据仅单格心，海域分区为教学用途。增量更新、独立任务队列、更多格心外部验证属于尚未实现方向。来源README.md、docs/traceability.md、docs/verification.md。',INK)
    assert len(PAGES)==10
    chars=html.unescape(''.join(re.sub('<[^>]+>','',p['body']+p['note']) for p in PAGES))
    fonts=font_face(400,chars)+font_face(700,chars)
    (OUT/'shared/fonts.css').write_text(fonts,encoding='utf-8')
    manifest=[];portable=[];sections=[];notes=[]
    for i,p in enumerate(PAGES,1):
        filename=f'{i:02d}.html';doc=document(p['body'],p['title'],fonts,p['bg'],p['note'])
        (OUT/'slides'/filename).write_text(doc,encoding='utf-8')
        manifest.append({'file':'slides/'+filename,'label':p['title'],'thumb':f'thumbs/{i:02d}.png'})
        portable.append({'file':'data:text/html;base64,'+base64.b64encode(doc.encode()).decode(),'label':p['title']})
        sections.append(f'<section class="slide {"active" if i==1 else ""}" data-slide="{i}" style="background:{p["bg"]}">{p["body"]}<aside class="speaker-notes">{html.escape(p["note"])}</aside></section>')
        notes.append({'page':i,'title':p['title'],'note':p['note']})
    (OUT/'index.html').write_text(shell(manifest,'海温智测｜视觉重构版'),encoding='utf-8')
    (OUT.parent/'海温智测-视觉重构版.html').write_text(shell(portable,'海温智测｜视觉重构版'),encoding='utf-8')
    export_css='.slide{display:none!important}.slide.active{display:block!important}body{overflow:hidden;background:#fff}'
    export_js='window.deck={showSlide(i){document.querySelectorAll("section.slide").forEach((s,n)=>s.classList.toggle("active",n===i));return i}};'
    export='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>海温智测视觉重构版转换源</title><style>'+fonts+CSS+export_css+'</style><body>'+''.join(sections)+'<script>'+export_js+'</script></body></html>'
    (ROOT/'.local/deck-redesign/海温智测-视觉重构版.html').write_text(export,encoding='utf-8')
    (OUT/'notes.json').write_text(json.dumps(notes,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Built ten pages, multi-file gallery, portable HTML, and conversion source.')

def forecast_page():
    b=mark()+t(88,142,1740,'先验证，再预测。',94,INK,700,1.2)
    b+=t(92,270,1680,'同一格心的历史海温、统计外推与误差，放在同一个时间背景下阅读。',32,MUTED)
    series=json.loads((ASSETS/'example-series.json').read_text(encoding='utf-8-sig'))['items'][-30:]
    predictions=[p for p in json.loads((ASSETS/'example-forecasts.json').read_text(encoding='utf-8-sig'))['items'] if p['run_id']==3]
    # Scientific line diagram: x one day per step, y 18–24°C, all points retained.
    def xy(i,v): return 130+i*34.2,755-(v-18)*62
    curve=['<svg xmlns="http://www.w3.org/2000/svg" width="1230" height="450" viewBox="60 345 1230 450">']
    for v in (18,20,22,24):
        y=xy(0,v)[1];curve.append(f'<path d="M130 {y}H1224" stroke="#d7e0e8" stroke-width="1"/>');b+=t(75,y-20,48,str(v),24,MUTED,align='right')
    values=[q['sst'] for q in series];points=[xy(i,v) for i,v in enumerate(values)]
    curve.append('<path d="'+' '.join(('M' if i==0 else 'L')+f'{x:.2f},{y:.2f}' for i,(x,y) in enumerate(points))+'" fill="none" stroke="#087e89" stroke-width="5"/>')
    upper=[xy(30+i,p['upper_bound']) for i,p in enumerate(predictions)];lower=[xy(30+i,p['lower_bound']) for i,p in enumerate(predictions)]
    curve.append('<polygon points="'+' '.join(f'{x:.2f},{y:.2f}' for x,y in upper+lower[::-1])+'" fill="#f8dfd2"/>')
    future=[points[-1]]+[xy(30+i,p['predicted_sst']) for i,p in enumerate(predictions)]
    curve.append('<path d="'+' '.join(('M' if i==0 else 'L')+f'{x:.2f},{y:.2f}' for i,(x,y) in enumerate(future))+'" fill="none" stroke="#d66235" stroke-width="4" stroke-dasharray="9 6"/>')
    for x,y in future[1:]: curve.append(f'<circle cx="{x}" cy="{y}" r="7" fill="#d66235"/>')
    curve.append('</svg>');chart=ASSETS/'forecast-plot.svg';chart.write_text(''.join(curve),encoding='utf-8');b+=pic(chart,60,345,1230,450)
    b+=t(130,337,510,'29.125°N，123.125°E',27,TEAL,700)+t(1080,337,180,'预测及经验区间',24,ORANGE)
    b+=t(75,337,50,'°C',22,MUTED)+t(680,337,390,'图示：最近30日与3日外推',23,MUTED)
    for x,txt in [(130,'12-02'),(472,'12-12'),(814,'12-22'),(1086,'12-31'),(1185,'01-03')]: b+=t(x-10,783,110,txt,23,MUTED)
    b+=ln(1355,350,2,482,RULE)+t(1430,344,390,'三步长测试MAE / °C',27,MUTED)
    b+=t(1420,400,400,'0.3080',88,TEAL,700,1.2)+t(1430,524,390,'选定模型',28,MUTED)
    b+=t(1420,597,400,'0.3513',76,INK,700,1.2)+t(1430,703,390,'持续性基线',28,MUTED)
    b+=t(1428,792,400,'仅为单格心历史回测\n不等同于动力海洋预报',26,MUTED,400,1.6)
    b+=t(130,845,1120,'回测划分：2023—2025年完整1,096日序列',25,MUTED)
    for x,w,label,col in [(130,600,'60%训练',BLUE),(730,200,'20%验证',TEAL),(930,200,'20%测试',INK)]:
        b+=r(x,893,w,13,col)+t(x,922,w,label,25,col)
    b+=foot('回测：2026-10-26　资料截至2025-12-31　目标日2026-01-01—03　｜　science.json；既有运行3')
    return b

def security_page():
    b=r(0,0,1920,1080,'#f0f5fa')+mark()+t(88,142,1744,'可以自然地问，必须安全地查。',84,INK,700)
    b+=t(92,272,1740,'自然语言与手动SQL，共用同一条查询防线。',33,MUTED)
    b+=r(88,370,1100,475,'#fff','',14)+pic(ROOT/'docs/media/latest/query-result.png',108,402,1060,410,(304,1134,1080,1434))
    b+=t(92,894,1090,'实查189,608行',62,BLUE,700)+t(95,978,1000,'2026-11-08手动SQL；历史模型联调记录为2026-10-26。',23,MUTED)
    for y,head,detail in [(370,'AST校验','校验语句、函数与嵌套作用域'),(524,'视图白名单','只开放5个科学语义视图'),(678,'数据库只读','独立ocean_reader角色与只读事务')]:
        b+=r(1280,y+15,11,11,TEAL,radius=6)+t(1315,y,510,head,35,INK,700)+t(1315,y+62,510,detail,26,MUTED)
        if y<678: b+=ln(1285,y+46,2,90,RULE)
    b+=t(1280,874,240,'5秒',58,TEAL,700)+t(1565,874,260,'500行',58,INK,700)
    b+=t(1285,953,250,'语句超时',25,MUTED)+t(1570,953,250,'结果上限',25,MUTED)
    return b

def performance_page():
    b=r(0,0,1920,1080,INK)+mark(True)+t(88,150,900,'索引设计，\n用执行计划说话。',86,'#fff',700,1.3)
    b+=t(1110,142,715,'0.076',154,'#72ded6',700,1.1)+t(1120,335,650,'ms，正常规划器执行中位数',29,'#cad9e9')
    b+=t(1110,466,715,'68.662',111,'#fff',700,1.1)+t(1120,615,650,'ms，事务内禁用索引访问对照',29,'#cad9e9')
    b+=r(88,470,875,400,'#233d59','',10)
    sql=['SELECT observed_on, sst','FROM observations','WHERE point_id = 1',"  AND observed_on >= DATE '2025-10-03'",'ORDER BY observed_on;']
    for i,s in enumerate(sql): b+=t(126,508+i*61,800,s,30,'#d7edf4')
    b+=t(1120,757,690,'189,608行资料，7次热缓存执行。\n两组仅改变事务内索引访问设置。',30,'#cad9e9',400,1.65)
    b+=t(90,915,1730,'Bitmap Index Scan　→　Bitmap Heap Scan　→　Sort',35,'#72ded6',500)
    b+=foot('2026-10-26实验。仅代表特定查询与环境，不是全系统响应时间。索引：(point_id, observed_on)。',True)
    return b

def evidence_page():
    b=mark()+t(88,143,1740,'新版界面，经得起逐项检查。',84,INK,700)
    b+=r(88,322,1135,605,'#eef5fa')+t(126,350,1040,'2026年11月8日',38,BLUE,700)
    b+=t(120,437,260,'26',110,BLUE,700,1.2)+t(430,465,740,'项前端测试通过',42,INK,700)+t(432,535,740,'合成HTTP夹具；类型检查与生产构建通过。',26,MUTED)
    b+=ln(126,616,1054,1)+t(120,648,260,'7',110,BLUE,700,1.2)+t(430,675,740,'页桌面与手机检查',42,INK,700)
    b+=t(432,745,740,'1440px / 390px无页面横溢和脚本错误；\n导航焦点、Escape关闭与焦点恢复通过。',27,MUTED,400,1.65)
    b+=pic(ROOT/'docs/media/latest/observations-mobile.png',1290,338,535,564,(0,275,390,686))
    b+=t(1292,925,530,'真实手机界面：筛选与导出范围明确。',23,MUTED)
    b+=foot('历史验收另列：2026-10-26后端95项测试，pg_dump恢复核对行数、日期和SST总和一致。')
    return b

def closing_page():
    b=mark(True)+t(88,172,1744,'把事实存好，\n让分析有据可查。',114,'#fff',700,1.28)
    b+=t(95,529,1730,'业务键保护粒度　　数据库角色约束权限　　来源与运行记录支撑结论',36,'#a9dfe5')
    b+=ln(92,652,1736,1,'#41607e')
    b+=t(92,704,780,'已完成',36,'#fff',700)+t(92,774,780,'本地应用、迁移与SQL、真实资料导入、\n安全问数、分析记录、课程报告与验证证据。',31,'#c8d8e9',400,1.7)
    b+=t(1060,704,760,'适用范围',36,'#fff',700)+t(1060,774,760,'当前为历史资料、单机单API进程；\n预测回测证据限于一个示范格心。',31,'#c8d8e9',400,1.7)
    b+=foot('尚未实现：定期增量更新、独立任务队列、更多格心外部验证。　｜　数据库系统原理课程设计',True)
    return b

if __name__=='__main__':
    args=argparse.ArgumentParser();args.add_argument('--full',action='store_true');opts=args.parse_args()
    if opts.full: full()
    else: demos()
