// Run with a locally installed Playwright or PLAYWRIGHT_MODULE_PATH.
// The process uses a fresh headless profile; no personal browser data is accessed.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const root = path.resolve(__dirname, '..');
const env = Object.fromEntries(fs.readFileSync(path.join(root, '.env'), 'utf8').split(/\r?\n/).filter(line => line && !line.startsWith('#') && line.includes('=')).map(line => [line.slice(0, line.indexOf('=')), line.slice(line.indexOf('=') + 1)]));
const output = path.join(root, '.local', 'screenshots');
fs.mkdirSync(output, {recursive:true});

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless:true });
  const context = await browser.newContext({ viewport:{width:1440,height:1000}, locale:'zh-CN', reducedMotion:'reduce' });
  const page = await context.newPage();
  const errors = [];
  const evidence = {captured_at:new Date().toISOString(), checks:[], console_errors:errors};
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('http://127.0.0.1:5173', {waitUntil:'networkidle'});
  await page.screenshot({path:path.join(output,'00-login.png'),fullPage:true});
  await page.getByLabel('用户名', {exact:true}).fill('admin');
  await page.getByLabel('密码', {exact:true}).fill(env.BOOTSTRAP_ADMIN_PASSWORD);
  await page.getByRole('button', {name:'进入工作空间'}).click();
  await page.getByRole('navigation').first().waitFor();
  await page.waitForLoadState('networkidle');
  await page.getByText('2025-12-31',{exact:true}).first().waitFor({timeout:30000});
  await page.screenshot({path:path.join(output,'01-dashboard.png'),fullPage:true});
  assert((await page.locator('body').innerText()).includes('2025-12-31'));
  evidence.checks.push({workflow:'login_and_real_dashboard',passed:true});
  const routes = ['observations','alerts','forecasts','ai','sources','admin'];
  for (const [index, route] of routes.entries()) {
    await page.goto(`http://127.0.0.1:5173/${route}`, {waitUntil:'networkidle'});
    await page.locator('h1').waitFor();
    if (route === 'forecasts') {
      await page.waitForFunction(() => !!document.querySelector('.forecast-controls select')?.value);
    }
    await page.locator('.loading-state').first().waitFor({state:'hidden',timeout:60000});
    await page.screenshot({path:path.join(output,`${String(index+2).padStart(2,'0')}-${route}.png`),fullPage:true});
    evidence.checks.push({route,heading:await page.locator('h1').allTextContents(),horizontal_overflow:await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth+2)});
  }
  await page.goto('http://127.0.0.1:5173/ai', {waitUntil:'networkidle'});
  await page.locator('h1').waitFor();
  await page.getByRole('button', {name:'安全 SQL',exact:true}).click();
  await page.getByLabel('只读 SQL', {exact:true}).fill('SELECT COUNT(*) AS total_count FROM v_observations');
  await page.getByRole('button', {name:'执行安全查询'}).click();
  await page.getByText('189608',{exact:true}).waitFor({timeout:30000});
  await page.screenshot({path:path.join(output,'08-ai-result.png'),fullPage:true});
  evidence.checks.push({workflow:'manual_SQL_browser_result',passed:true});
  await page.setViewportSize({width:390,height:844});
  await page.goto('http://127.0.0.1:5173/',{waitUntil:'networkidle'});
  await page.getByText('2025-12-31',{exact:true}).first().waitFor({timeout:30000});
  await page.screenshot({path:path.join(output,'09-mobile.png'),fullPage:true});
  evidence.mobile_overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth+2);
  assert.equal(errors.length, 0, errors.join('\n'));
  assert.equal(evidence.mobile_overflow,false);
  fs.mkdirSync(path.join(root,'docs','evidence'),{recursive:true});
  fs.writeFileSync(path.join(root,'docs','evidence','browser-verification.json'),JSON.stringify(evidence,null,2));
  await browser.close();
  console.log(JSON.stringify({result:'passed',checks:evidence.checks.length,screenshots:output}));
})().catch(error => { console.error(error.message); process.exit(1); });
