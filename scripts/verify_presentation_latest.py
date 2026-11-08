from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / 'docs/presentation/海温智测-最新版系统开发.html'
OUT = ROOT / '.local/presentation-latest/html-verified'
OUT.mkdir(parents=True, exist_ok=True)

GEOMETRY = '''() => {
 const stage = document.querySelector('.deck-stage');
 const slide = document.querySelector('.slide.active');
 const s = stage.getBoundingClientRect(), scale = s.width/1920;
 const issues=[];
 for (const el of slide.querySelectorAll('[data-edit-id]')) {
   const r=document.createRange();r.selectNodeContents(el);
   for(const b of r.getClientRects()) {
     if(b.width < 1 || b.height < 1) continue;
     if(b.left<s.left-2||b.top<s.top-2||b.right>s.right+2||b.bottom>s.bottom+2)
       issues.push({id:el.dataset.editId,text:el.textContent.slice(0,80),kind:'text outside stage'});
   }
 }
 return {stageWidth:stage.offsetWidth,stageHeight:stage.offsetHeight,
 renderedWidth:s.width,renderedHeight:s.height,
 viewportOverflow:document.documentElement.scrollWidth>innerWidth || document.documentElement.scrollHeight>innerHeight,
 issues, editables:slide.querySelectorAll('[data-edit-id]').length};
}'''

with sync_playwright() as p:
    browser=p.chromium.launch(channel='msedge', headless=True)
    context=browser.new_context(viewport={'width':1280,'height':720},reduced_motion='reduce',accept_downloads=True)
    page=context.new_page()
    errors=[]
    requests=[]
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.on('request', lambda req: requests.append(req.url) if req.url.startswith(('http://','https://')) else None)
    page.route('http://**/*', lambda route: route.abort())
    page.route('https://**/*', lambda route: route.abort())
    page.goto(DECK.as_uri())
    page.evaluate('document.fonts.ready')
    count=page.locator('.slide').count()
    assert count==10, count
    data={'pages':[],'phone':[]}
    for i in range(count):
        page.evaluate('(i)=>window.deck.showSlide(i)',i)
        page.wait_for_timeout(350)
        page.screenshot(path=str(OUT/f'slide-{i+1:02}.png'))
        data['pages'].append({'page':i+1,**page.evaluate(GEOMETRY)})
    page.set_viewport_size({'width':390,'height':844})
    for i in range(count):
        page.evaluate('(i)=>window.deck.showSlide(i)',i)
        page.wait_for_timeout(250)
        data['phone'].append({'page':i+1,**page.evaluate(GEOMETRY)})
    page.screenshot(path=str(OUT/'phone.png'))
    page.set_viewport_size({'width':1280,'height':720})
    page.evaluate('window.deck.showSlide(0)')
    page.keyboard.press('ArrowRight')
    data['arrow_navigation']=page.locator('.slide').nth(1).evaluate('(el)=>el.classList.contains("active")')
    page.keyboard.press('Space')
    data['space_navigation']=page.locator('.slide').nth(2).evaluate('(el)=>el.classList.contains("active")')
    page.keyboard.press('e')
    data['editing_enabled']=page.locator('[contenteditable="true"]').count()>0
    with page.expect_download() as event:
        page.keyboard.press('Control+s')
    download=event.value
    download.save_as(OUT/'edited-export.html')
    data['html_download_bytes']=(OUT/'edited-export.html').stat().st_size
    data['external_requests']=requests
    data['page_errors']=errors
    data['font_status']=page.evaluate('document.fonts.status')
    browser.close()
    (OUT/'verification.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    failures=[a for k in ('pages','phone') for a in data[k] if a['issues'] or a['viewportOverflow'] or a['stageWidth']!=1920 or a['stageHeight']!=1080]
    print(json.dumps({'pages':count,'geometry_failures':failures,'external_requests':requests,'errors':errors,'navigation':[data['arrow_navigation'],data['space_navigation']],'editing':data['editing_enabled'],'download_bytes':data['html_download_bytes']},ensure_ascii=True))
    assert not failures and not errors and not requests
    assert data['arrow_navigation'] and data['space_navigation'] and data['editing_enabled']
