import {createRequire} from 'node:module';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const require=createRequire(path.join(process.env.OCEAN_NODE_MODULES,'_resolve.cjs'));
const {chromium}=require('playwright');
const root=process.cwd(),stem=path.join(root,'docs/presentation/海温智测-11月进展汇报');
const out=path.join(root,'docs/presentation/progress-20261110/verification');
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch().catch(()=>chromium.launch({channel:'msedge'}));
const context=await browser.newContext({viewport:{width:1920,height:1080},reducedMotion:'reduce'});
const page=await context.newPage(),errors=[],external=[],report=[];
page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(/^https?:/.test(r.url()))external.push(r.url())});
await page.route(/^https?:/,r=>r.abort());
await page.goto(pathToFileURL(stem+'.html').href);await page.evaluate(()=>document.fonts.ready);
for(let i=0;i<10;i++){
 await page.evaluate(i=>window.deck.showSlide(i),i);await page.waitForTimeout(250);
 const check=await page.evaluate(()=>{
  const texts=[...document.querySelectorAll('.slide.active [data-edit-id]')],bad=[],overlaps=[];
  for(const p of texts){const range=document.createRange();range.selectNodeContents(p);const box=p.getBoundingClientRect();for(const b of range.getClientRects())if(b.left<-1||b.top<-1||b.right>1921||b.bottom>1081||b.right>box.right+2)bad.push({id:p.dataset.editId,text:p.textContent,rect:[b.left,b.top,b.right,b.bottom]})}
  for(let a=0;a<texts.length;a++)for(let b=a+1;b<texts.length;b++){const r=texts[a].getBoundingClientRect(),s=texts[b].getBoundingClientRect();const w=Math.min(r.right,s.right)-Math.max(r.left,s.left),h=Math.min(r.bottom,s.bottom)-Math.max(r.top,s.top);if(w>5&&h>5)overlaps.push([texts[a].textContent,texts[b].textContent,Math.round(w),Math.round(h)])}
  return {outOfBounds:bad,textBoxOverlaps:overlaps,images:[...document.querySelectorAll('.slide.active img')].every(i=>i.complete&&i.naturalWidth>0),text:[...document.querySelectorAll('.slide.active .copy')].map(p=>p.textContent).join('\n')};
 });
 await page.screenshot({path:path.join(out,`html-${String(i+1).padStart(2,'0')}.png`)});report.push({page:i+1,...check});
}
await page.evaluate(()=>window.deck.showSlide(0));await page.keyboard.press('ArrowRight');const navigation=await page.evaluate(()=>window.deck.i===1);
await page.reload();const restores=await page.evaluate(()=>window.deck.i===1);
await page.keyboard.press('e');const editing=await page.locator('[contenteditable="true"]').count()>0;await page.keyboard.press('Escape');
await page.setViewportSize({width:390,height:844});await page.waitForTimeout(350);const phone=await page.evaluate(()=>({width:document.querySelector('.deck-stage').getBoundingClientRect().width,height:document.querySelector('.deck-stage').getBoundingClientRect().height,overflow:document.documentElement.scrollWidth>innerWidth||document.documentElement.scrollHeight>innerHeight}));
await page.screenshot({path:path.join(out,'phone.png')});
await page.setViewportSize({width:1920,height:1080});await page.waitForTimeout(250);await page.evaluate(()=>window.deck.showSlide(0));
await page.pdf({path:stem+'.pdf',width:'1920px',height:'1080px',printBackground:true,margin:{top:0,bottom:0,left:0,right:0}});
const imgs=await Promise.all(Array.from({length:10},async(_,i)=>`<figure><img src="data:image/png;base64,${(await fs.readFile(path.join(out,`html-${String(i+1).padStart(2,'0')}.png`))).toString('base64')}"><figcaption>${String(i+1).padStart(2,'0')}</figcaption></figure>`));
await page.setViewportSize({width:1600,height:1230});await page.setContent('<style>html,body{margin:0;background:#d7dbe1}main{display:grid;grid-template-columns:repeat(3,512px);gap:16px;padding:16px}figure{margin:0}img{width:512px;height:288px;display:block}figcaption{font:14px Arial;padding:5px;color:#1c2644}</style><main>'+imgs.join('')+'</main>');
await page.screenshot({path:path.join(out,'contact-sheet.png'),fullPage:true});
const result={errors,external,navigation,restores,editing,phone,report};await fs.writeFile(path.join(out,'html-verification.json'),JSON.stringify(result,null,2));console.log(JSON.stringify({...result,report:report.map(({text,...r})=>r)}));await browser.close();
