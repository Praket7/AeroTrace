import { test, after } from 'node:test';
import assert from 'node:assert/strict';
import { chromium } from 'playwright';
import { createServer } from 'node:http';
import { readFile, mkdir } from 'node:fs/promises';
import { resolve, extname, sep } from 'node:path';

const root = resolve('dist/public');
const artifacts = resolve(process.env.REPLAY_ARTIFACTS ?? 'test-results/replay');
const mime = {'.html':'text/html', '.js':'text/javascript', '.mjs':'text/javascript', '.css':'text/css', '.json':'application/json', '.jsonl':'application/x-ndjson'};
let server, browser;
after(async () => { await browser?.close(); if (server?.listening) await new Promise(r => server.close(r)); });

test('synthetic workstation seek, frame states and comparison', async () => {
  await mkdir(artifacts, {recursive: true});
  server = createServer(async (req, res) => {
    try {
      const path = resolve(root, '.' + decodeURIComponent(new URL(req.url, 'http://localhost').pathname));
      if (!path.startsWith(root + sep)) throw new Error('outside root');
      const file = path.endsWith(sep) ? path + 'index.html' : path;
      const data = await readFile(file);
      res.writeHead(200, {'content-type': mime[extname(file)] ?? 'application/octet-stream'}); res.end(data);
    } catch { res.writeHead(404); res.end('Not found'); }
  });
  await new Promise((resolve, reject) => { server.once('error', reject); server.listen(0, '127.0.0.1', resolve); });
  browser = await chromium.launch({headless: true, ...(process.env.REPLAY_BROWSER_CHANNEL ? {channel: process.env.REPLAY_BROWSER_CHANNEL} : {}), args: ['--use-gl=angle', '--use-angle=swiftshader']});
  const page = await browser.newPage({viewport: {width: 1440, height: 900}, deviceScaleFactor: 1});
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('requestfailed', request => errors.push(`${request.method()} ${request.url()}: ${request.failure()?.errorText}`));
  const screenshot = name => page.screenshot({path: `${artifacts}/${name}.png`, fullPage: true});
  const seek = async value => page.locator('#playback-seek').evaluate((el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); }, value);
  try {
    await page.goto(`http://127.0.0.1:${server.address().port}/web/index.html`, {waitUntil: 'networkidle'});
    await page.waitForFunction(() => document.querySelector('#studio-scene-status').textContent.includes('synthetic preview'));
    assert.equal(await page.locator('#workspace-provenance').innerText(), 'Workspace source: synthetic fixture');
    // Usability task: inspect a failed mission bookmark and determine what
    // evidence is available at that time without mistaking it for a detection.
    assert.match(await page.locator('.timeline-track').innerText(), /illustrative labels only.*not detected outcomes.*no linked cause or run data/i);
    await page.locator('#failure-bookmarks button').filter({hasText: 'Synthetic tracking loss'}).click();
    assert.match(await page.locator('#playback-time').innerText(), /4\.00 \/ 10\.00 s/);
    assert.match(await page.locator('#timeline-selected').innerText(), /No telemetry sample at cursor.*Synthetic tracking loss/);
    await page.locator('[data-studio-nav="logs"]').first().click();
    assert.equal(await page.locator('#workspace-provenance').innerText(), 'Workspace source: synthetic fixture');
    assert.equal(await page.locator('#playback-status').innerText(), 'Paused synthetic fixture');
    await page.locator('#studio-scrub').evaluate(el => { el.value = '0'; el.dispatchEvent(new Event('input', {bubbles:true})); });
    assert.match(await page.locator('#studio-time').innerText(), /00:00:00\.000/);
    await page.locator('[data-transport="forward"]').click();
    assert.match(await page.locator('#studio-time').innerText(), /00:00:01\.000/);
    await page.locator('[data-studio-nav="settings"]').click();
    assert.equal(await page.locator('#studio-environment').isVisible(), true);
    await page.locator('#studio-lighting').selectOption('overcast');
    await page.locator('#studio-environment-reset').click();
    assert.equal(await page.locator('#studio-lighting').inputValue(), 'daylight');
    await page.locator('[aria-label="Close environment settings"]').click();
    await page.locator('[data-camera="reset"]').click();
    await page.locator('#studio-legacy > summary').click();
    await page.waitForFunction(() => document.querySelector('#investigation-time').textContent.includes('0.00'));
    assert.equal(await page.getByRole('slider', {name: 'Seek fixture simulation time'}).count(), 1);
    assert.equal(await page.locator('#investigation-alignment').getAttribute('role'), 'status');
    await page.locator('#playback-seek').focus();
    assert.equal(await page.locator('#playback-seek').evaluate(el => getComputedStyle(el).outlineWidth), '3px');
    await seek('2000');
    assert.match(await page.locator('#investigation-time').innerText(), /2\.00 s/);
    assert.match(await page.locator('#investigation-frames').innerText(), /fixture-capture-1.*fixture-delivery-1/);
    assert.equal(await page.locator('#investigation-original').isVisible(), true);
    assert.equal(await page.locator('#investigation-delivered').isVisible(), true);
    assert.match(await page.locator('#investigation-alignment').innerText(), /fresh \(sample age 0 ns\)/);
    await screenshot('seek-frame-pair');
    await seek('6000');
    assert.equal(await page.locator('#investigation-original').isVisible(), false);
    assert.equal(await page.locator('#investigation-delivered').isVisible(), false);
    assert.match(await page.locator('#investigation-delivered-missing').innerText(), /No delivered frame/);
    assert.match(await page.locator('#investigation-event').innerText(), /Synthetic perturbation/);
    await screenshot('missing-frame');
    await seek('4000');
    assert.match(await page.locator('#investigation-alignment').innerText(), /mapped simulation time unavailable; uncertainty unavailable.*No validated mapping/);
    await seek('6000');
    assert.match(await page.locator('#investigation-alignment').innerText(), /STALE \(sample age 500000000 ns; limit 250000000 ns\)/);
    await seek('8000');
    assert.match(await page.locator('#investigation-alignment').innerText(), /Reset boundary: a new mapping segment is required/);
    await screenshot('alignment-states');
    await page.locator('#comparison-mode').selectOption('independent');
    await page.locator('#comparison-baseline-time').evaluate(el => { el.value = '2000'; el.dispatchEvent(new Event('input', {bubbles:true})); });
    await page.locator('#comparison-perturbed-time').evaluate(el => { el.value = '1000'; el.dispatchEvent(new Event('input', {bubbles:true})); });
    assert.match(await page.locator('#comparison-baseline-position').innerText(), /2\.0 s.*2\.0, 0\.0, -3\.0 m/);
    assert.match(await page.locator('#comparison-perturbed-position').innerText(), /1\.0 s.*0\.7, 0\.4, -3\.0 m/);
    await page.locator('#comparison-mode').selectOption('shared');
    assert.equal(await page.locator('#comparison-perturbed-time').isDisabled(), true);
    assert.match(await page.locator('#comparison-perturbed-position').innerText(), /2\.0 s.*1\.2, 1\.0, -3\.0 m/);
    await screenshot('comparison');
    assert.deepEqual(errors, [], `Browser errors: ${errors.join('\n')}`);
  } catch (error) {
    await screenshot('failure').catch(() => {});
    throw error;
  } finally { await page.close(); }
});

test.todo('select a recorded replay camera and verify the selected frame follows seek: no replay camera selector or recording is connected');
