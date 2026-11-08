import {createRequire} from 'node:module';import path from 'node:path';import fs from 'node:fs/promises';import {pathToFileURL} from 'node:url';
const require=createRequire(path.join(process.env.OCEAN_NODE_MODULES,'_resolve.cjs'));
const {chromium}=require('playwright');
const browser=await chromium.launch().catch(()=>chromium.launch({channel:'msedge'}));
const ctx=await browser.newContext({viewport:{width:1440,height:900}});const p=await ctx.newPage();
const errors=[],external=[];p.on('pageerror',e=>errors.push(String(e)));p.on('request',r=>{if(/^https?:/.test(r.url()))external.push(r.url())});
await p.route(/^https?:/,r=>r.abort());
const url=pathToFileURL(path.resolve('docs/presentation/海温智测-视觉重构版.html')).href;
await p.goto(url);await p.waitForTimeout(800);
const count=await p.locator('#wall .card').count();if(count!==10)throw new Error('Expected ten overview cards');
await p.locator('#wall .card').nth(2).click();await p.waitForTimeout(200);
const chosen=await p.locator('#counter').innerText();
await p.keyboard.press('ArrowRight');await p.waitForTimeout(200);const next=await p.locator('#counter').innerText();
await p.reload();await p.waitForTimeout(200);const restored=await p.locator('#counter').innerText();
await p.keyboard.press('Escape');const mode=await p.locator('body').getAttribute('data-mode');
const views=[];
for(const size of [{width:1440,height:900},{width:390,height:844}]){
 await p.setViewportSize(size);await p.goto(url+'#6');await p.waitForTimeout(500);
 const view=await p.evaluate(()=>{const r=document.querySelector('#stage').getBoundingClientRect();return {width:innerWidth,height:innerHeight,scroll:[document.documentElement.scrollWidth,document.documentElement.scrollHeight],stage:[r.width,r.height]}});
 views.push(view);if(view.scroll[0]>size.width||view.scroll[1]>size.height)throw new Error('Viewport overflow');
 await p.screenshot({path:`.local/deck-redesign/screens/portable-${size.width}.png`});
}
if(!chosen.startsWith('3 / 10')||!next.startsWith('4 / 10')||next!==restored||mode!=='overview'||errors.length||external.length)throw new Error(JSON.stringify({chosen,next,restored,mode,errors,external}));
await fs.writeFile('docs/presentation/huashu-v2/html-verification.json',JSON.stringify({overview_count:count,selected:chosen,arrow_navigation:next,reload_restored:restored,escape_mode:mode,views,errors,external_requests:external},null,2));
console.log('Portable HTML: 10 pages, navigation, reload persistence, overview, phone fit, offline checks passed.');await browser.close();
