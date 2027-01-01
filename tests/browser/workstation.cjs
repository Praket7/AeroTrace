const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

(async () => {
  const browser = await chromium.launch({ headless: true, ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}) });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(pathToFileURL(path.resolve(__dirname, '../../web/index.html')).href);
    const scene = page.locator('#scene-panel');
    const inspector = page.locator('#inspector-panel');
    const viewport = page.locator('.viewport');
    const timeline = page.locator('.timeline');
    assert(await scene.isVisible());
    assert(await inspector.isVisible());
    const boxes = await Promise.all([scene, viewport, inspector, timeline].map(el => el.boundingBox()));
    assert(boxes[0].x < boxes[1].x && boxes[1].x < boxes[2].x, 'desktop panels should be ordered horizontally');
    assert(boxes[1].width / 1440 >= .55 && boxes[1].width / 1440 <= .65, 'desktop viewport should dominate width');
    assert(boxes[3].y >= boxes[1].y + boxes[1].height && boxes[3].width === 1440, 'timeline should span below panels');
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    await page.screenshot({ path: '/tmp/aerotrace-workstation-desktop.png' });
    await page.setViewportSize({ width: 390, height: 844 });
    assert.equal(await scene.isVisible(), false);
    assert.equal(await inspector.isVisible(), false);
    assert(await viewport.isVisible());
    assert(await timeline.isVisible());
    await page.getByRole('button', { name: 'Scene', exact: true }).click();
    assert(await scene.isVisible());
    assert.equal(await page.getByRole('button', { name: 'Scene', exact: true }).getAttribute('aria-expanded'), 'true');
    await page.getByRole('button', { name: 'Inspector', exact: true }).click();
    assert.equal(await scene.isVisible(), false);
    assert(await inspector.isVisible());
    await page.getByRole('button', { name: 'Inspector', exact: true }).click();
    assert.equal(await inspector.isVisible(), false);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    assert(await page.getByRole('button', { name: 'Play', exact: true }).isDisabled());
    await page.screenshot({ path: '/tmp/aerotrace-workstation-narrow.png', fullPage: true });
    console.log('Workstation layout and narrow panel controls passed (1440×900, 390×844).');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
