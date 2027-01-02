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
    await page.locator('[data-studio-nav="settings"]').click();
    assert(await page.locator('#studio-environment').isVisible());
    await page.locator('[aria-label="Close environment settings"]').click();
    await page.locator('#native-replay-entry').click();
    assert.equal(await page.locator('#native-replay-import').isVisible(), true);
    assert.equal(await page.locator('#native-replay-import').evaluate(el => document.activeElement === el), true);

    for (const width of [1024, 768, 390, 320]) {
      await page.setViewportSize({ width, height: 844 });
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `no horizontal overflow at ${width}px`);
      assert(await viewport.isVisible(), `scene remains visible at ${width}px`);
      assert(await page.locator('#studio-scrub').isVisible(), `timeline transport remains visible at ${width}px`);
    }
    assert.deepEqual(errors, [], errors.join('\n'));
    console.log('Atelier workstation controls and responsive layout passed at 1440, 1024, 768, 390, and 320 px.');
  } finally {
    await browser?.close();
    if (server.listening) await new Promise(resolve => server.close(resolve));
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
