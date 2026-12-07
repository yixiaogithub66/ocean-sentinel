"""Three two-page HTML design studies for the November progress deck.

Only authoring and local assets; no database or external model calls.
Uses the existing fontTools runtime for deterministic open-font subsetting.
"""
from __future__ import annotations
import base64
import html
import json
import os
import re
from io import BytesIO
from pathlib import Path
from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/presentation/progress-20261110'
DEMOS = OUT / 'design-demos'
FS = Path.home() / '.codex/skills/frontend-slides'
HD = Path.home() / '.codex/skills/huashu-design'
FONT = Path(os.environ['LOCALAPPDATA']) / 'html-to-pptx/fonts'
ASSET = ROOT / 'docs/presentation/huashu-v2/shared/assets'
BASE = (FS / 'viewport-base.css').read_text(encoding='utf-8')
NAMES = ['白底产品出版', '深海技术简报', '工程剖面图解']

def data_uri(path: Path) -> str:
    mime = {'.svg':'image/svg+xml','.png':'image/png','.jpg':'image/jpeg'}[path.suffix]
    return f'data:{mime};base64,' + base64.b64encode(path.read_bytes()).decode()

def txt(x,y,w,value,size=32,color='#142d32',weight=400,serif=False,lh=1.5):
    return f'<p class="copy {"serif" if serif else ""}" data-edit-id="t{txt.seq()}" style="left:{x}px;top:{y}px;width:{w}px;font-size:{size}px;color:{color};font-weight:{weight};line-height:{lh}">{html.escape(value)}</p>'
txt.n = 0
def seq():
    txt.n += 1
    return txt.n
txt.seq = seq

def rect(x,y,w,h,fill,border='',radius=0):
    return f'<div class="shape" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{fill};border:{"1px solid " + border if border else "none"};border-radius:{radius}px"></div>'

def line(x,y,w,color='#b7cccf',h=2):
    return rect(x,y,w,h,color)

def img(path,x,y,w,h,alt):
    return f'<img class="media" alt="{html.escape(alt)}" src="{data_uri(path)}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;object-fit:contain">'

def screenshot(x,y,w,h,source_box=(0,0,1440,1138)):
    # Viewport crop only. Original screenshot bytes remain untouched.
    sx,sy,sw,sh=source_box
    scale=min(w/sw,h/sh)
    path=ROOT/'docs/media/latest/dashboard.png'
    return f'<div class="screenshot" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"><img alt="2026年11月8日真实海域总览界面局部" src="{data_uri(path)}" style="position:absolute;width:{1440*scale}px;max-width:none;max-height:none;left:{-sx*scale}px;top:{-sy*scale}px"></div>'

def brand(dark=False):
    return img(ROOT/'frontend/public/favicon.svg',88,54,46,46,'海温智测标志')+txt(152,57,600,'海温智测  Ocean Sentinel',26,'#E2DCD0' if dark else '#29474d',500)

def curve(x,y,w,h,dark=False):
    rows=json.loads((ASSET/'example-series.json').read_text(encoding='utf-8-sig'))['items']
    c='#c8a870' if dark else '#087f8c'; muted='#c2c7d0' if dark else '#65747c'
    grid='#40506c' if dark else '#cfdbdf'
    px=lambda i: x+70+i*(w-100)/(len(rows)-1)
    py=lambda v:y+26+(30-v)/12*(h-70)
    body=''
    for v in (20,24,28):
        body+=line(x+70,py(v),w-100,grid,1)+txt(x,py(v)-18,60,str(v),22,muted)
    points=' '.join(f'{px(i):.2f},{py(r["sst"]):.2f}' for i,r in enumerate(rows))
    body+=f'<svg class="media" style="left:0;top:0;width:1920px;height:1080px" viewBox="0 0 1920 1080"><polyline points="{points}" fill="none" stroke="{c}" stroke-width="4"/></svg>'
    body+=txt(x+70,y+h-24,360,'2025-10-03',22,muted)+txt(x+w-190,y+h-24,210,'2025-12-31',22,muted)
    return body

def a_cover():
    b=brand()+txt(90,187,780,'海温智测',146,weight=700,lh=1.2)
    b+=txt(96,388,660,'把真实海温资料\n组织成可追溯的分析。',51,weight=500,lh=1.5)
    b+=txt(98,602,630,'应用系统开发进展',34,'#087f8c',700)
    b+=txt(98,673,650,'监测、异常、预测与智能问数\n在本地工作空间中完成。',31,'#596e72',lh=1.65)
    b+=rect(884,142,948,748,'#eef4f4')
    b+=screenshot(910,169,896,695)
    b+=txt(914,914,890,'当前界面 · 2026-11-08真实截图',23,'#596e72')
    b+=line(96,888,700,'#142d32',3)
    b+=txt(96,920,700,'189,608 条记录 / 173 个分析格心',31,weight=700)
    b+=txt(96,988,1700,'数据库系统原理课程设计    2026年11月    |    资料覆盖：2023—2025，连续1,096日',24,'#596e72')
    return b

def a_product():
    b=brand()+txt(90,142,1720,'从查看资料，到完成一次分析。',76,weight=700,lh=1.3)
    b+=txt(96,258,1700,'七个业务页面已贯通，三种角色各有清晰的操作边界。',33,'#596e72')
    b+=screenshot(90,365,1180,605,(300,140,1110,570))
    for y,title,detail in [(376,'查看者','海域总览、观测筛选\n逐点时序与CSV导出'),(580,'分析员','确认异常、运行预测\n自然语言与安全SQL查询'),(784,'管理员','维护用户、网格和规则\n导入资料并查看审计')]:
        b+=line(1355,y+15,42,'#087f8c',5)+txt(1418,y-12,390,title,40,weight=700)
        b+=txt(1418,y+66,390,detail,29,'#596e72',lh=1.65)
    b+=txt(96,1006,1720,'截图：2026-11-08；资料末日：2025-12-31。权限由后端逐次校验，历史资料日期保留可见。',23,'#596e72')
    return b

def b_cover():
    b=brand(True)+txt(96,183,1130,'海温智测',154,'#f0ece3',700,True,1.25)
    b+=txt(104,405,1080,'一套面向真实海温资料的\n本地监测与分析系统。',45,'#e2dcd0',400,True,1.6)
    b+=line(1244,216,1,'#69728a',360)
    b+=txt(1320,231,520,'189,608',98,'#c8a870',400,True,1.2)
    b+=txt(1324,370,470,'条已导入记录',31,'#e2dcd0')
    b+=txt(1324,453,470,'173 个分析格心\n2023—2025 · 连续1,096日',28,'#c2c7d0',lh=1.75)
    b+=txt(104,622,1250,'一条真实时间序列：29.125°N，123.125°E / 海温 °C',24,'#c2c7d0')
    b+=curve(100,686,1710,242,True)
    b+=txt(104,1000,1720,'数据库系统原理课程设计    2026年11月    |    应用系统开发进展',25,'#e2dcd0')
    return b

def b_product():
    b=brand()+txt(90,143,1715,'查看、分析与管理，各有位置。',80,'#1c2644',700,True,1.35)
    b+=txt(96,298,200,'7',184,'#1c2644',400,True,1.0)+txt(312,372,290,'个业务页面\n三种访问角色',31,'#1c2644',lh=1.65)
    for y,title,detail in [(562,'查看者','查看海温与已有分析结果'),(704,'分析员','处理异常、预测与问数'),(846,'管理员','管理用户、规则与资料')]:
        b+=txt(102,y,465,title,34,'#1c2644',700,True)+txt(102,y+57,500,detail,28,'#5a6373')
    b+=screenshot(674,315,1160,638,(265,110,1175,646))
    b+=txt(680,981,1150,'2026-11-08真实界面；操作权限由API统一校验。',24,'#5a6373')
    return b

def c_cover():
    b=brand()+txt(90,162,1150,'海温智测',136,weight=700,lh=1.2)
    b+=txt(96,350,1640,'从公开资料，到关系存储，再到可验证的分析。',45,'#31565b',500)
    b+=line(105,665,1710,'#acc4c9',4)
    b+=rect(96,515,410,310,'#e2f0ef')+txt(130,547,340,'真实资料',43,weight=700)
    b+=txt(130,640,340,'NOAA OISST',33,'#087f8c',700)+txt(130,714,340,'日尺度网格分析\n173 个海洋格心',28,'#31565b',lh=1.6)
    b+=rect(692,477,535,388,'#087f8c')+txt(735,516,450,'PostgreSQL',60,'#fff',700)
    b+=txt(736,638,450,'189,608 条记录',45,'#fff',700)+txt(736,741,450,'12张表 · 5个视图 · 2个触发器',26,'#fff')
    for y,label in [(490,'空间与时序监测'),(635,'阈值预警与统计预测'),(780,'受限SQL与分析审计')]:
        b+=rect(1414,y,416,108,'#fff','#90b3b8')+txt(1445,y+29,360,label,30,weight=500)
    b+=txt(96,925,1715,'应用系统开发进展',36,'#087f8c',700)
    b+=txt(96,995,1715,'数据库系统原理课程设计    2026年11月    |    历史资料：2023—2025，连续1,096日',25,'#596e72')
    return b

def c_product():
    b=brand()+txt(90,148,1750,'同一份资料，支持三类工作。',78,weight=700,lh=1.3)
    b+=txt(96,263,1700,'七个页面围绕读取、分析和管理展开；权限在服务端落实。',33,'#596e72')
    for i,(title,detail) in enumerate([('查看者','总览、筛选、时序与导出'),('分析员','异常确认、预测与问数'),('管理员','账户、规则、资料与审计')]):
        y=418+i*174
        b+=rect(96,y,220,100,'#087f8c' if i==1 else '#e2f0ef')
        b+=txt(122,y+26,176,title,34,'#fff' if i==1 else '#142d32',700)
        b+=line(316,y+50,90,'#91b2b7',3)+txt(445,y+28,420,detail,28,'#31565b')
    b+=screenshot(920,385,920,586,(300,300,1110,707))
    b+=txt(98,998,1720,'实际界面采集于2026-11-08；图中为NOAA分析网格，资料末日2025-12-31。',24,'#596e72')
    return b

def alternatives():
    # Six genuine content-bearing cover drafts, not diagnostic placeholders.
    c3=brand()+txt(90,160,1730,'真实资料，已进入应用。',99,weight=700)+screenshot(90,344,1240,604,(300,140,1110,540))
    c3+=txt(1410,378,390,'189,608',75,'#087f8c',700)+txt(1414,490,390,'条真实记录\n173 个分析格心\n连续1,096日',32,'#31565b',lh=1.9)+txt(96,997,1700,'海温智测应用系统开发进展    2026年11月',26,'#596e72')
    c4=brand()+txt(90,176,1720,'海温智测',124,weight=700)+txt(98,364,1700,'数据、分析与审计，连成一条可复查的路径。',46,'#31565b')
    c4+=txt(98,516,1720,'189,608',208,'#087f8c',700,lh=1.1)+txt(110,806,1400,'条记录，来自2023—2025年173个分析格心。',38)
    c4+=txt(110,982,1700,'应用系统开发进展    2026年11月',26,'#596e72')
    c6=rect(0,0,1920,1080,'#f2eee5')+txt(100,120,750,'海温智测',133,'#273d37',700,True,1.35)
    c6+=txt(108,340,720,'海洋资料的组织，\n与一次分析的依据。',52,'#273d37',400,True,1.6)
    c6+=txt(108,750,650,'应用系统开发进展\n数据库系统原理课程设计',30,'#637167',400,True,1.8)
    c6+=line(872,116,2,'#c7c8b9',800)+txt(980,130,810,'189,608 条真实记录',47,'#273d37',700,True)
    c6+=txt(983,240,800,'173个分析格心，覆盖2023—2025年。\nNOAA网格分析资料，非实体测站。',30,'#637167',400,True,1.8)+curve(945,463,870,360)
    c6+=txt(985,900,790,'单格心90日真实时序 / °C',25,'#637167',400,True)
    return [a_cover(),b_cover(),c3,c4,c_cover(),c6]

def font_css(chars):
    result=[]
    for family in ('NotoSansSC','NotoSerifSC'):
        for weight in (400,700):
            font=TTFont(FONT/f'{family}-w{weight}.ttf',recalcTimestamp=False)
            opt=subset.Options();opt.flavor='woff2'
            worker=subset.Subsetter(options=opt);worker.populate(text=chars);worker.subset(font)
            font.flavor='woff2';stream=BytesIO();font.save(stream)
            name='Noto Sans SC' if family=='NotoSansSC' else 'Noto Serif SC'
            result.append(f"@font-face{{font-family:'{name}';font-weight:{weight};src:url(data:font/woff2;base64,{base64.b64encode(stream.getvalue()).decode()}) format('woff2');font-display:block}}")
    return ''.join(result)

CSS="""
/* === AUTHORED CONTENT === */
*{box-sizing:border-box}.copy{position:absolute;margin:0;white-space:pre-line;font-family:'Noto Sans SC';z-index:3;letter-spacing:0}.copy.serif{font-family:'Noto Serif SC'}.shape,.media,.screenshot{position:absolute}.shape{z-index:0}.media,.screenshot{z-index:1}.screenshot{overflow:hidden;background:#fff}.slide{font-family:'Noto Sans SC'}.speaker-notes{display:none}.copy{transition:opacity .3s ease}.deck-controls{display:flex;gap:10px;align-items:center;padding:8px 14px;background:#142d32;color:#fff;border-radius:8px;font:16px 'Noto Sans SC';opacity:0;transition:opacity .2s}.deck-controls:hover,.deck-controls:focus-within{opacity:1}.deck-controls button{border:1px solid #6a8c92;background:transparent;color:white;padding:6px 10px;cursor:pointer}.edit-hotzone{position:fixed;left:0;top:0;width:90px;height:80px;z-index:999}.edit-toggle{position:fixed;left:14px;top:14px;opacity:0;pointer-events:none;z-index:1001;border:1px solid #709298;background:#142d32;color:#fff;padding:8px 14px}.edit-toggle.show,.edit-toggle.active{opacity:1;pointer-events:auto}.editing [data-edit-id]{outline:1px dashed #c8a870}.editing [contenteditable]:focus{outline:3px solid #087f8c}
"""

JS="""
/* === FIXED-STAGE CONTROLLER === */
class SlidePresentation{constructor(){this.stage=document.getElementById('deckStage');this.slides=[...document.querySelectorAll('.slide')];this.key=document.body.dataset.storage;this.i=Number(localStorage.getItem(this.key)||0);this.editing=false;this.fit();addEventListener('resize',()=>this.fit());this.showSlide(this.i);document.getElementById('prev').onclick=()=>this.showSlide(this.i-1);document.getElementById('next').onclick=()=>this.showSlide(this.i+1);document.getElementById('edit').onclick=()=>this.toggleEdit();document.getElementById('save').onclick=()=>this.export();document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();this.export();return}if(e.key==='Escape'&&this.editing){this.toggleEdit();return}if(e.target.isContentEditable)return;if(e.key.toLowerCase()==='e')this.toggleEdit();if(['ArrowRight','PageDown',' '].includes(e.key)){e.preventDefault();this.showSlide(this.i+1)}if(['ArrowLeft','PageUp'].includes(e.key)){e.preventDefault();this.showSlide(this.i-1)}});let at=0;addEventListener('wheel',e=>{if(!this.editing&&Math.abs(e.deltaY)>25&&Date.now()-at>450){this.showSlide(this.i+Math.sign(e.deltaY));at=Date.now()}},{passive:true});let sx=0;addEventListener('touchstart',e=>sx=e.changedTouches[0].clientX,{passive:true});addEventListener('touchend',e=>{const dx=e.changedTouches[0].clientX-sx;if(!this.editing&&Math.abs(dx)>45)this.showSlide(this.i+(dx<0?1:-1))},{passive:true});const h=document.getElementById('hot'),b=document.getElementById('edit');let timer;const show=()=>{clearTimeout(timer);b.classList.add('show')},hide=()=>timer=setTimeout(()=>{if(!this.editing)b.classList.remove('show')},400);h.onmouseenter=b.onmouseenter=show;h.onmouseleave=b.onmouseleave=hide;try{const edits=JSON.parse(localStorage.getItem(this.key+'-edits')||'{}');document.querySelectorAll('[data-edit-id]').forEach(p=>{if(p.dataset.editId in edits)p.textContent=edits[p.dataset.editId]})}catch{};document.addEventListener('input',()=>this.saveEdits())}fit(){const k=Math.min(innerWidth/1920,innerHeight/1080);this.stage.style.transform=`translate(${(innerWidth-1920*k)/2}px,${(innerHeight-1080*k)/2}px) scale(${k})`}showSlide(i){this.i=Math.max(0,Math.min(Number(i),this.slides.length-1));this.slides.forEach((s,n)=>{s.classList.toggle('active',n===this.i);s.classList.toggle('visible',n===this.i)});document.getElementById('count').textContent=`${this.i+1} / ${this.slides.length}`;localStorage.setItem(this.key,this.i)}toggleEdit(){this.editing=!this.editing;document.body.classList.toggle('editing',this.editing);document.querySelectorAll('[data-edit-id]').forEach(p=>p.contentEditable=String(this.editing));document.getElementById('edit').classList.toggle('active',this.editing)}saveEdits(){const edits={};document.querySelectorAll('[data-edit-id]').forEach(p=>edits[p.dataset.editId]=p.textContent);localStorage.setItem(this.key+'-edits',JSON.stringify(edits))}export(){this.saveEdits();const copy=document.documentElement.cloneNode(true);copy.querySelectorAll('[contenteditable]').forEach(p=>p.removeAttribute('contenteditable'));copy.querySelector('body').classList.remove('editing');const blob=new Blob(['<!doctype html>'+copy.outerHTML],{type:'text/html;charset=utf-8'});const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=document.title+'.html';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}}window.deck=new SlidePresentation();
"""

def deck(pages,bgs,title,fonts,key):
    sections=''.join(f'<section class="slide {"active visible" if i==0 else ""}" style="background:{bg}">{body}</section>' for i,(body,bg) in enumerate(zip(pages,bgs,strict=True)))
    return f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>{fonts}{BASE}{CSS}</style></head><body data-storage="{key}"><div class="deck-viewport"><main class="deck-stage" id="deckStage">{sections}</main></div><nav class="deck-controls"><button id="prev" aria-label="上一页">上一页</button><span id="count"></span><button id="next" aria-label="下一页">下一页</button><button id="save">保存HTML</button></nav><div class="edit-hotzone" id="hot"></div><button class="edit-toggle" id="edit">编辑 E</button><script>{JS}</script></body></html>'

def main():
    DEMOS.mkdir(parents=True,exist_ok=True)
    candidates=alternatives()
    full=[[a_cover(),a_product()],[b_cover(),b_product()],[c_cover(),c_product()]]
    chars=html.unescape(re.sub('<[^>]+>','',''.join(candidates)+''.join(''.join(p) for p in full)))+'上一页下一页编辑保存HTML0123456789 /'
    fonts=font_css(chars)
    bgs=['#ffffff','#1c2644','#ffffff','#ffffff','#f5f8f7','#f2eee5']
    for i,(body,bg) in enumerate(zip(candidates,bgs,strict=True),1):
        (DEMOS/f'candidate-{i}.html').write_text(deck([body],[bg],'海温智测',fonts,f'progress-candidate-{i}'),encoding='utf-8')
    for i,pages in enumerate(full,1):
        folder=DEMOS/f'dir-{i}';folder.mkdir(exist_ok=True)
        colors=[['#fff','#fff'],['#1c2644','#f0ece3'],['#f5f8f7','#fff']][i-1]
        (DEMOS/f'dir-{i}.html').write_text(deck(pages,colors,f'海温智测 · {NAMES[i-1]}',fonts,f'progress-direction-{i}'),encoding='utf-8')
        manifest=[]
        for j,(body,bg) in enumerate(zip(pages,colors,strict=True),1):
            filename=f'{j:02}.html';(folder/filename).write_text(deck([body],[bg],'海温智测',fonts,f'progress-{i}-{j}'),encoding='utf-8')
            manifest.append({'file':filename,'label':'海温智测' if j==1 else '产品与角色'})
        shell=(HD/'assets/deck_index.html').read_text(encoding='utf-8')
        shell=re.sub(r'window.DECK_MANIFEST = \[.*?\];','window.DECK_MANIFEST = '+json.dumps(manifest,ensure_ascii=False)+';',shell,flags=re.S)
        shell=shell.replace("// window.DECK_OVERVIEW = 'grid';","window.DECK_OVERVIEW = 'grid';")
        (folder/'index.html').write_text(shell,encoding='utf-8')
    thumbs='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>海温智测 · 六个设计候选</title><style>body{background:#e5ebee;margin:0;padding:32px;font:18px "Noto Sans SC"}main{display:grid;grid-template-columns:repeat(3,480px);gap:24px}figure{margin:0}iframe{width:480px;height:270px;border:0}figcaption{padding:10px 0;color:#253c45}'+fonts+'</style><main>'
    labels=['A · 理性产品出版','B · 深海技术简报','备选 · 科学年报','备选 · 证据版面','C · 工程剖面图解','备选 · 海洋研究册']
    thumbs+=''.join(f'<figure><iframe src="candidate-{i}.html"></iframe><figcaption>{label}</figcaption></figure>' for i,label in enumerate(labels,1))+'</main></html>'
    (DEMOS/'thumbs.html').write_text(thumbs,encoding='utf-8')
    print('Built six candidates and three two-page directions.')

if __name__=='__main__':main()
