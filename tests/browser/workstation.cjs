const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

(async () => {
  const browser = await chromium.launch({ headless: true, ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}) });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(pathToFileURL(path.resolve(__dirname, '../../web/index.html')).href);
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
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
