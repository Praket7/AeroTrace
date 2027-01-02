const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { createServer } = require('node:http');
const { readFile } = require('node:fs/promises');
const path = require('node:path');
const { extname, sep } = require('node:path');

const root = path.resolve(__dirname, '../..');
const mime = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml' };

(async () => {
  const server = createServer(async (req, res) => {
    try {
      const file = path.resolve(root, `.${decodeURIComponent(new URL(req.url, 'http://localhost').pathname)}`);
      if (file !== root && !file.startsWith(root + sep)) throw new Error('outside root');
      const data = await readFile(file);
      res.writeHead(200, { 'content-type': mime[extname(file)] ?? 'application/octet-stream', 'cache-control': 'no-store' });
      res.end(data);
    } catch { res.writeHead(404); res.end('Not found'); }
  });
  await new Promise((resolve, reject) => { server.once('error', reject); server.listen(0, '127.0.0.1', resolve); });
  let browser;
  try {
    browser = await chromium.launch({ headless: true, ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}) });
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(`http://127.0.0.1:${server.address().port}/web/index.html`);
    const viewport = page.locator('.studio-view');
    const inspector = page.locator('.studio-inspector');
    const timeline = page.locator('.studio-timeline');
    assert(await viewport.isVisible() && await inspector.isVisible() && await timeline.isVisible());
    assert.equal(await page.locator('.studio-rail').count(), 0, 'the duplicate rail is removed');
    assert.match(await page.locator('.studio-preview-label').innerText(), /synthetic preview/i);
    assert.match(await page.locator('#studio-timeline-source').innerText(), /synthetic preview.*modeled values/i);
    assert.equal(await page.locator('.studio-tracks label[hidden]').count(), 2, 'confidence and battery stay unavailable in the synthetic preview');
    assert(await page.locator('[data-track-value="alt"]').evaluate(el => el.textContent !== '—'), 'default synthetic preview plots its modeled height value');
    assert(await page.locator('[data-track-value="vel"]').evaluate(el => el.textContent !== '—'), 'default synthetic preview plots its modeled vertical speed value');
    assert(await page.locator('[data-track-value="yaw"]').evaluate(el => el.textContent !== '—'), 'default synthetic preview plots its modeled heading value');
    const defaultPlot = await page.locator('#studio-plot').evaluate(el => { const c=el.getContext('2d'), image=c.getImageData(0,0,el.width,el.height).data; let colored=0; for(let i=0;i<image.length;i+=4) if(image[i+1]>80 && image[i+2]>100) colored++; return colored; });
    assert(defaultPlot > 10, 'default synthetic preview draws color-coded plotted lanes');
    const stage = await page.locator('.studio-stage').boundingBox();
    assert(stage.width / 1440 >= .60, 'the scene is the primary desktop surface');
    await page.locator('.studio-tree > summary').click();
    assert.equal(await page.locator('.studio-tree').evaluate(el => el.open), true);
    await page.locator('[data-camera="pan"]').click();
    assert.equal(await page.locator('[data-camera="pan"]').getAttribute('class'), 'is-active');
    await page.locator('[data-camera="reset"]').click();
    const altTrack = page.locator('[data-track="alt"]');
    await altTrack.uncheck();
    assert.equal(await altTrack.isChecked(), false);
    assert.equal(await page.locator('[data-studio-nav="settings"]').count(), 0, 'obsolete settings-tab hook is absent');
    assert.match(await page.locator('#native-replay-entry').getAttribute('href'), /tools\.html#native-replay-import$/);
    await page.goto(`http://127.0.0.1:${server.address().port}/web/index.html?mode=demo`);
    await page.waitForFunction(() => document.body.classList.contains('synthetic-demo-mode'));
    assert.match(await page.locator('#studio-timeline-source').innerText(), /synthetic demo.*modeled trajectory/i);
    assert.equal(await page.locator('.studio-tracks label[hidden]').count(), 2, 'fixture-only metrics stay hidden in demo mode');
    assert.equal(await page.locator('.studio-tracks label[hidden]').evaluateAll(xs => xs.every(x => getComputedStyle(x).display === 'none')), true);
    await page.locator('[data-track="vel"]').uncheck();
    assert.equal(await page.locator('[data-track="vel"]').isChecked(), false, 'metric visibility control remains functional');
    await page.locator('[data-track="vel"]').check();
    const demo = await page.evaluate(() => ({
      width:document.querySelector('#studio-plot').width,
      height:document.querySelector('#studio-plot').height,
      ticks:[...document.querySelectorAll('#studio-ticks span')].map(x=>x.textContent),
      values:[...document.querySelectorAll('[data-track-value]')].map(x=>x.textContent),
      scales:[...document.querySelectorAll('[data-track-scale]')].map(x=>x.textContent)
    }));
    assert(demo.width > 0 && demo.height > 0);
    assert.deepEqual(demo.ticks.slice(0,2), ['0 s','6 s']);
    assert(demo.values.slice(0,3).every(x => x !== '—'), 'current values are present for enabled demo metrics');
    assert(demo.scales.slice(0,3).every(x => /[0-9].*–.*[0-9]/.test(x)), 'each enabled lane exposes its computed numeric range');

    for (const width of [1440, 1024, 768, 390, 320]) {
      await page.setViewportSize({ width, height: 844 });
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `no horizontal overflow at ${width}px`);
      assert(await viewport.isVisible(), `scene remains visible at ${width}px`);
      assert(await page.locator('#studio-scrub').isVisible(), `timeline transport remains visible at ${width}px`);
      assert(await page.locator('#studio-plot').isVisible(), `timeline plot remains visible at ${width}px`);
      assert.equal(await page.locator('.studio-top').evaluate(el => el.scrollWidth <= el.clientWidth), true, `topbar fits at ${width}px`);
      assert.equal(await page.locator('.studio-view-bar').evaluate(el => el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight), true, `view status controls fit without clipping at ${width}px`);
      assert.equal(await page.locator('#demo-restart').isVisible(), true, `restart stays visible at ${width}px`);
      assert(await page.locator('.studio-preview-label').evaluate(el => { const r=el.getBoundingClientRect(); return r.width>0 && r.left>=0 && r.right<=innerWidth && r.top>=0 && r.bottom<=document.querySelector('.studio-view-bar').getBoundingClientRect().bottom; }), `synthetic status is visible inside the view bar at ${width}px`);
      assert(await page.locator('.studio-tracks label:visible').evaluateAll(xs => xs.every(x => { const r=x.getBoundingClientRect(); return r.height>=36 && r.right<=innerWidth; })), `metric controls have readable hit areas at ${width}px`);
      assert(await page.locator('[data-track-value="alt"]').evaluate(el => getComputedStyle(el).fontSize >= '12px'), 'current metric values remain readable');
    }
    assert.deepEqual(errors, [], errors.join('\n'));
    console.log('Atelier workstation controls and responsive layout passed at 1440, 1024, 768, 390, and 320 px.');
  } finally {
    await browser?.close();
    if (server.listening) await new Promise(resolve => server.close(resolve));
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
