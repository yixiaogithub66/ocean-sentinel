// Run with a locally installed Playwright or PLAYWRIGHT_MODULE_PATH.
// The process uses a fresh headless profile; no personal browser data is accessed.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const root = path.resolve(__dirname, '..');
const baseUrl = process.env.OCEAN_BASE_URL || 'http://127.0.0.1:5173';
const env = Object.fromEntries(fs.readFileSync(path.join(root, '.env'), 'utf8').split(/\r?\n/).filter(line => line && !line.startsWith('#') && line.includes('=')).map(line => [line.slice(0, line.indexOf('=')), line.slice(line.indexOf('=') + 1)]));
const expectedLatestDate = process.env.OCEAN_EXPECTED_LATEST_DATE || '2026-01-07';
const expectedObservationCount = process.env.OCEAN_EXPECTED_OBSERVATION_COUNT || '190819';
const expectedMhwEventCount = process.env.OCEAN_EXPECTED_MHW_EVENTS || '2546';
const expectedExportRows = Number(process.env.OCEAN_EXPECTED_EXPORT_ROWS || '1211');
const evidencePath = process.env.OCEAN_EVIDENCE_PATH || path.join(root, 'docs', 'evidence', 'browser-verification.json');
const output = path.join(root, '.local', 'screenshots');
fs.mkdirSync(output, {recursive:true});

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless:true });
  const context = await browser.newContext({ viewport:{width:1440,height:1000}, locale:'zh-CN', reducedMotion:'reduce' });
  const page = await context.newPage();
  page.setDefaultTimeout(60000);
  const errors = [];
  const evidence = {captured_at:new Date().toISOString(), expected:{latest_date:expectedLatestDate,observation_count:expectedObservationCount,mhw_event_count:expectedMhwEventCount}, checks:[], console_errors:errors};
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(baseUrl, {waitUntil:'networkidle'});
  await page.screenshot({path:path.join(output,'00-login.png'),fullPage:true});
  await page.getByLabel('用户名', {exact:true}).fill('admin');
  await page.getByLabel('密码', {exact:true}).fill(env.BOOTSTRAP_ADMIN_PASSWORD);
  await page.getByRole('button', {name:'进入工作空间'}).click();
  await page.getByRole('navigation').first().waitFor();
  await page.waitForLoadState('networkidle');
  await page.getByText(expectedLatestDate,{exact:true}).first().waitFor({timeout:30000});
  await page.screenshot({path:path.join(output,'01-dashboard.png'),fullPage:true});
  assert((await page.locator('body').innerText()).includes(expectedLatestDate));
  evidence.checks.push({workflow:'login_and_real_dashboard',passed:true});
  evidence.checks.push({route:'dashboard',heading:await page.locator('h1').allTextContents(),horizontal_overflow:await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth+2)});
  const routes = ['observations','alerts','forecasts','ai','sources','admin'];
  for (const [index, route] of routes.entries()) {
    await page.goto(`${baseUrl}/${route}`, {waitUntil:'networkidle'});
    await page.locator('h1').waitFor();
    if (route === 'forecasts') {
      await page.waitForFunction(() => !!document.querySelector('.analysis-forecast-controls select')?.value);
    }
    await page.locator('.loading-state').first().waitFor({state:'hidden',timeout:60000});
    await page.screenshot({path:path.join(output,`${String(index+2).padStart(2,'0')}-${route}.png`),fullPage:true});
    evidence.checks.push({route,heading:await page.locator('h1').allTextContents(),horizontal_overflow:await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth+2)});
  }
  await page.goto(`${baseUrl}/ai`, {waitUntil:'networkidle'});
  await page.locator('h1').waitFor();
  await page.getByRole('button', {name:'安全 SQL',exact:true}).click();
  await page.getByLabel('只读 SQL', {exact:true}).fill('SELECT COUNT(*) AS total_count FROM v_observations');
  await page.getByRole('button', {name:'执行安全查询'}).click();
  await page.getByText(expectedObservationCount,{exact:true}).waitFor({timeout:30000});
  await page.screenshot({path:path.join(output,'08-ai-result.png'),fullPage:true});
  evidence.checks.push({workflow:'manual_SQL_browser_result',passed:true});
  await page.goto(`${baseUrl}/alerts`, {waitUntil:'networkidle'});
  await page.getByRole('button',{name:'海洋热浪',exact:true}).click();
  await page.getByText('标准30年基线',{exact:true}).first().waitFor();
  await page.getByText(`${Number(expectedMhwEventCount).toLocaleString('zh-CN')} 条`,{exact:true}).waitFor();
  await page.screenshot({path:path.join(output,'10-alerts-mhw.png'),fullPage:true});
  evidence.checks.push({workflow:'standard_30y_mhw_events',passed:true,event_count:Number(expectedMhwEventCount)});
  await page.goto(`${baseUrl}/observations`, {waitUntil:'networkidle'});
  await page.locator('.loading-state').first().waitFor({state:'hidden',timeout:60000});
  await page.getByLabel('开始日期').fill('2026-01-01');
  await page.getByLabel('结束日期').fill('2026-01-07');
  await page.waitForFunction(() => {
    const button = document.querySelector('button[aria-describedby="observation-export-scope"]');
    return button instanceof HTMLButtonElement && !button.disabled;
  });
  const [csvResponse] = await Promise.all([
    page.waitForResponse(response => response.url().includes('/observations/export') && response.request().method() === 'GET', {timeout:120000}),
    page.getByRole('button',{name:'导出 CSV',exact:true}).click(),
  ]);
  assert.equal(csvResponse.status(), 200);
  assert.match(csvResponse.headers()['content-type'] || '', /text\/csv/i);
  const csvBody = await csvResponse.body();
  const csvPath = path.join(output,'observations-export.csv');
  fs.writeFileSync(csvPath, csvBody);
  const csvHeader = csvBody.toString('utf8').split(/\r?\n/,1)[0];
  assert.match(csvHeader, /observed_on/);
  assert.match(csvHeader, /sst/);
  const exportRowCount = Number(csvResponse.headers()['x-export-row-count']);
  assert.equal(exportRowCount, expectedExportRows);
  evidence.checks.push({workflow:'csv_export',passed:true,bytes:csvBody.length,http_status:csvResponse.status(),export_row_count:exportRowCount,header:csvHeader.slice(0,200)});
  await page.setViewportSize({width:390,height:844});
  evidence.mobile_checks = [];
  for (const [route, name] of [['/','dashboard'],['/observations','observations'],['/alerts','alerts'],['/forecasts','forecasts'],['/ai','ai'],['/sources','sources'],['/admin','admin']]) {
    await page.goto(`${baseUrl}${route}`,{waitUntil:'networkidle'});
    await page.locator('h1').waitFor();
    await page.locator('.loading-state').first().waitFor({state:'hidden',timeout:60000}).catch(() => {});
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth+2);
    evidence.mobile_checks.push({route:name,horizontal_overflow:overflow});
    await page.screenshot({path:path.join(output,`mobile-${name}.png`),fullPage:true});
  }
  evidence.mobile_overflow = evidence.mobile_checks.some(check => check.horizontal_overflow);
  assert.equal(errors.length, 0, errors.join('\n'));
  const desktopOverflow = evidence.checks.filter(check => check.route && check.horizontal_overflow);
  assert.equal(desktopOverflow.length, 0, `desktop overflow: ${desktopOverflow.map(check => check.route).join(', ')}`);
  assert.equal(evidence.mobile_overflow,false);
  fs.mkdirSync(path.dirname(evidencePath),{recursive:true});
  fs.writeFileSync(evidencePath,JSON.stringify(evidence,null,2));
  await browser.close();
  console.log(JSON.stringify({result:'passed',checks:evidence.checks.length,screenshots:output}));
})().catch(error => { console.error(error.message); process.exit(1); });
