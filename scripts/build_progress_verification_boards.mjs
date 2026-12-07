import {createRequire} from 'node:module';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const require=createRequire(path.join(process.env.OCEAN_NODE_MODULES,'_resolve.cjs'));
const {chromium}=require('playwright'),root=process.cwd(),out=path.join(root,'docs/presentation/progress-20261110/verification');
const browser=await chromium.launch().catch(()=>chromium.launch({channel:'msedge'}));
const page=await browser.newPage({viewport:{width:1920,height:1080}});
const stem=path.join(root,'docs/presentation/海温智测-11月进展汇报');
let aud=await fs.readFile(stem+'.audited.html','utf8');
aud=aud.replace('</style>',".deck-controls button{font:inherit}.edit-toggle{font:16px 'Noto Sans SC'}</style>");await fs.writeFile(stem+'.audited.html',aud);
await page.goto(pathToFileURL(stem+'.html').href);await page.evaluate(()=>document.fonts.ready);
const contrast=[];
for(let i=0;i<9;i++){
 await page.evaluate(i=>window.deck.showSlide(i),i);
 contrast.push(await page.evaluate(()=>{
  const rgb=s=>s.match(/[\d.]+/g)?.slice(0,3).map(Number);
  const lum=a=>a.map(x=>x/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4).reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
  return [...document.querySelectorAll('.slide.active .copy')].map(p=>{const b=p.getBoundingClientRect(),x=Math.min(b.right-1,b.left+12),y=b.top+parseFloat(getComputedStyle(p).fontSize)/2;
   const stack=document.elementsFromPoint(x,y),bg=stack.map(e=>getComputedStyle(e).backgroundColor).find(c=>c!=='rgba(0, 0, 0, 0)'&&c!=='transparent')||getComputedStyle(document.querySelector('.slide.active')).backgroundColor;
   const a=lum(rgb(getComputedStyle(p).color)),z=lum(rgb(bg));return {text:p.textContent.slice(0,24),size:parseFloat(getComputedStyle(p).fontSize),contrast:(Math.max(a,z)+.05)/(Math.min(a,z)+.05)};
  });
 }));
}
await fs.writeFile(path.join(out,'actual-text-contrast.json'),JSON.stringify(contrast,null,2));
console.log(JSON.stringify({minContrast:Math.min(...contrast.flat().map(r=>r.contrast)),minTextPx:Math.min(...contrast.flat().map(r=>r.size)),below3:contrast.flat().filter(r=>r.contrast<3)}));
for(const kind of ['ppt-final','pdf']){
 const figs=await Promise.all(Array.from({length:10},async(_,i)=>`<figure><img src="data:image/png;base64,${(await fs.readFile(path.join(out,`${kind}-${String(i+1).padStart(2,'0')}.png`))).toString('base64')}"><figcaption>${String(i+1).padStart(2,'0')}</figcaption></figure>`));
 await page.setViewportSize({width:1600,height:1230});await page.setContent('<style>html,body{margin:0;background:#d7dbe1}main{display:grid;grid-template-columns:repeat(3,512px);gap:16px;padding:16px}figure{margin:0}img{width:512px;height:288px;display:block}figcaption{font:14px Arial;padding:5px;color:#1c2644}</style><main>'+figs.join('')+'</main>');
 await page.screenshot({path:path.join(out,kind+'-contact-sheet.png'),fullPage:true});
}
await browser.close();
