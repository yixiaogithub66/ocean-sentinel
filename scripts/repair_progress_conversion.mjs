// Local fixes to the converter working copy only; authoring source remains intact.
import {createRequire} from 'node:module';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const require=createRequire(path.join(process.env.OCEAN_NODE_MODULES,'_resolve.cjs'));
const {chromium}=require('playwright'),root=process.cwd(),stem=path.join(root,'docs/presentation/海温智测-11月进展汇报');
const browser=await chromium.launch().catch(()=>chromium.launch({channel:'msedge'}));
const page=await browser.newPage({viewport:{width:1920,height:1080}});
await page.goto(pathToFileURL(stem+'.html').href);await page.evaluate(()=>document.fonts.ready);
await page.evaluate(()=>window.deck.showSlide(6));await page.waitForTimeout(350);
const shot=await page.locator('.slide.active .screenshot').screenshot();
await fs.writeFile(path.join(root,'docs/presentation/progress-20261110/assets/query-result-crop.png'),shot);
let src=await fs.readFile(stem+'.html','utf8'),audited=await fs.readFile(stem+'.audited.html','utf8');
// Refresh only the map page and its newly added glyph subset from the content correction.
const sr=[...src.matchAll(/<section class="slide [\s\S]*?<\/section>/g)];
const ar=[...audited.matchAll(/<section class="slide [\s\S]*?<\/section>/g)];
audited=audited.replace(ar[2][0],sr[2][0]);
const fonts=s=>s.match(/<style>([\s\S]*?)\/\* 1\./)?.[1];
// Use the exact four @font-face declarations from the revised source.
const newFonts=src.match(/@font-face\{[^}]*\}/g).join('');
audited=audited.replace(/(?:@font-face\{[^}]*\}){4}/,newFonts);
// page 1: keep the transparent curve within its actual chart bounds.
audited=audited.replace(/<svg class="media" style="left:0;top:0;width:1920px;height:1080px" viewBox="0 0 1920 1080">([\s\S]*?)<\/svg>/,(_,body)=>{
 const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="1710" height="242" viewBox="100 686 1710 242">${body}</svg>`;
 return `<img class="media" alt="真实90日海温曲线" src="data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}" style="left:100px;top:686px;width:1710px;height:242px">`;
});
// page 7: the original browser viewport crop, avoiding an extreme negative image offset.
const revised=[...audited.matchAll(/<section class="slide [\s\S]*?<\/section>/g)];
const old=revised[6][0],fixed=old.replace(/<div class="screenshot"[\s\S]*?<\/div>/,`<img class="media" alt="2026年11月8日安全SQL查询结果的原始界面局部" src="data:image/png;base64,${shot.toString('base64')}" style="left:98px;top:375px;width:930px;height:539px;object-fit:contain">`);
if(old===fixed)throw Error('Missing target screenshot');audited=audited.replace(old,fixed);
await fs.writeFile(stem+'.audited.html',audited);await browser.close();console.log('Repaired audited HTML pages 1 and 7; synchronized factual map caption on page 3.');
