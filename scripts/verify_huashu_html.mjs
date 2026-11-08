import {createRequire} from 'node:module';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const require=createRequire(path.join(process.env.OCEAN_NODE_MODULES,'_resolve.cjs'));
const {chromium}=require('playwright');
const root=process.cwd();
const browser=await chromium.launch().catch(()=>chromium.launch({channel:'msedge'}));
const page=await browser.newPage({viewport:{width:1920,height:1080}});
const out=path.join(root,'.local/deck-redesign/screens');await fs.mkdir(out,{recursive:true});
const full=process.argv.includes('--full');
const deck=path.join(root,'docs/presentation/huashu-v2');
const files=full?(await fs.readdir(path.join(deck,'slides'))).filter(x=>x.endsWith('.html')).map(x=>'slides/'+x):['design-demos/thumbs.html',...Array.from({length:3},(_,i)=>[1,2].map(j=>`design-demos/dir-${i+1}/0${j}.html`)).flat()];
const report=[];const errors=[];page.on('pageerror',e=>errors.push(String(e)));
for(const f of files){
 await page.setViewportSize(f.endsWith('thumbs.html')?{width:1584,height:744}:{width:1920,height:1080});
 await page.goto(pathToFileURL(path.join(deck,f)).href);await page.evaluate(()=>document.fonts.ready);await page.waitForTimeout(150);
 const name=f.replaceAll('/','-').replace('.html','.png');await page.screenshot({path:path.join(out,name)});
 const bounds=await page.evaluate(()=>[...document.querySelectorAll('[data-edit-id]')].flatMap(p=>{const rg=document.createRange();rg.selectNodeContents(p);return [...rg.getClientRects()].filter(b=>b.left<-1||b.top<-1||b.right>1921||b.bottom>1081).map(()=>p.textContent)}));
 report.push({file:f,textOutside:bounds});
 if(full){await page.screenshot({path:path.join(deck,'thumbs',path.basename(f).replace('.html','.png'))});}
}
await fs.writeFile(path.join(out,full?'qa.json':'demo-qa.json'),JSON.stringify({pages:report,errors},null,2));
await browser.close();console.log(JSON.stringify({pages:report.length,errors,textOutside:report.filter(r=>r.textOutside.length)}));
