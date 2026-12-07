import {createRequire} from 'node:module';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const require=createRequire(path.join(process.env.OCEAN_NODE_MODULES,'_resolve.cjs'));
const {chromium}=require('playwright');
const root=process.cwd();
const base=path.join(root,'docs/presentation/progress-20261110/design-demos');
const out=path.join(root,'.local/progress-deck-20261110/screens');
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch().catch(()=>chromium.launch({channel:'msedge'}));
const context=await browser.newContext({viewport:{width:1920,height:1080},reducedMotion:'reduce'});
const page=await context.newPage();
const errors=[],external=[],report=[];
page.on('pageerror',e=>errors.push(e.message));
page.on('request',r=>{if(/^https?:/.test(r.url()))external.push(r.url())});
await page.route(/^https?:/,r=>r.abort());
for(let i=1;i<=3;i++){
 await page.goto(pathToFileURL(path.join(base,`dir-${i}.html`)).href);
 await page.evaluate(()=>document.fonts.ready);
 for(let j=0;j<2;j++){
  await page.evaluate(j=>window.deck.showSlide(j),j);
  await page.waitForTimeout(250);
  const check=await page.evaluate(()=>{
   const texts=[...document.querySelectorAll('.slide.active [data-edit-id]')];
   const bad=[];
   for(const p of texts){const range=document.createRange();range.selectNodeContents(p);const box=p.getBoundingClientRect();for(const b of range.getClientRects()){if(b.left<0||b.top<0||b.right>1921||b.bottom>1081||b.right>box.right+2)bad.push({id:p.dataset.editId,text:p.textContent,rect:[b.left,b.top,b.right,b.bottom]})}}
   const overlaps=[];for(let a=0;a<texts.length;a++)for(let b=a+1;b<texts.length;b++){const r=texts[a].getBoundingClientRect(),s=texts[b].getBoundingClientRect();const w=Math.min(r.right,s.right)-Math.max(r.left,s.left),h=Math.min(r.bottom,s.bottom)-Math.max(r.top,s.top);if(w>5&&h>5)overlaps.push([texts[a].textContent,texts[b].textContent,Math.round(w),Math.round(h)])}
   return {outOfBounds:bad,textBoxOverlaps:overlaps,images:[...document.querySelectorAll('.slide.active img')].every(i=>i.complete&&i.naturalWidth>0)};
  });
  await page.screenshot({path:path.join(out,`dir-${i}-${j+1}.png`)});
  report.push({direction:i,page:j+1,...check});
 }
 await page.setViewportSize({width:390,height:844});
 await page.waitForTimeout(350);
 await page.evaluate(()=>window.deck.showSlide(0));
 const fit=await page.evaluate(()=>({width:document.querySelector('.deck-stage').getBoundingClientRect().width,height:document.querySelector('.deck-stage').getBoundingClientRect().height,overflow:document.documentElement.scrollWidth>innerWidth||document.documentElement.scrollHeight>innerHeight}));
 report.push({direction:i,phone:fit});
 await page.setViewportSize({width:1920,height:1080});
 await page.waitForTimeout(350);
 await page.evaluate(()=>window.deck.showSlide(0));await page.keyboard.press('ArrowRight');
 if(await page.evaluate(()=>window.deck.i)!==1)throw new Error('Navigation failed');
 await page.reload();if(await page.evaluate(()=>window.deck.i)!==1)throw new Error('Position restore failed');
 await page.keyboard.press('e');if(!(await page.locator('[contenteditable="true"]').count()))throw new Error('Editing missing');
 await page.keyboard.press('Escape');
}
await page.setViewportSize({width:1552,height:730});
await page.goto(pathToFileURL(path.join(base,'thumbs.html')).href);await page.waitForTimeout(800);
await page.screenshot({path:path.join(out,'six-candidates.png')});
// Compose presentation preview sheets in HTML; screenshots remain unmodified.
for(let i=1;i<=3;i++){
 const images=await Promise.all([1,2].map(async j=>`data:image/png;base64,${(await fs.readFile(path.join(out,`dir-${i}-${j}.png`))).toString('base64')}`));
 const sheet=`<!doctype html><html><meta charset="utf-8"><style>html,body{margin:0;background:#e3e9ec}main{display:flex;gap:12px;padding:12px}img{width:768px;height:432px;display:block}</style><main>${images.map(src=>`<img src="${src}">`).join('')}</main></html>`;
 await page.setViewportSize({width:1572,height:456});await page.setContent(sheet);await page.screenshot({path:path.join(out,`direction-${i}.png`)});
}
await fs.writeFile(path.join(out,'verification.json'),JSON.stringify({errors,external,report},null,2));
console.log(JSON.stringify({errors,external,report}));await browser.close();
