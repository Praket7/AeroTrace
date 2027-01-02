import { test, after } from 'node:test';
import assert from 'node:assert/strict';
import { chromium } from 'playwright';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { resolve, extname, sep } from 'node:path';

const root = resolve('.');
const mime = {'.html':'text/html', '.js':'text/javascript', '.mjs':'text/javascript', '.css':'text/css', '.json':'application/json', '.jsonl':'application/x-ndjson', '.png':'image/png'};
let server, browser;
after(async () => { await browser?.close(); if (server?.listening) await new Promise(r => server.close(r)); });

test('observer performance sample includes frame, geometry and transfer evidence', async () => {
  server = createServer(async (req, res) => {
    try {
      const file = resolve(root, '.' + decodeURIComponent(new URL(req.url, 'http://localhost').pathname));
      if (!file.startsWith(root + sep)) throw new Error('outside root');
      const data = await readFile(file);
      res.writeHead(200, {'content-type': mime[extname(file)] ?? 'application/octet-stream', 'cache-control':'no-store'}); res.end(data);
    } catch { res.writeHead(404); res.end('Not found'); }
  });
  await new Promise((resolve, reject) => { server.once('error', reject); server.listen(0, '127.0.0.1', resolve); });
  browser = await chromium.launch({headless:true, ...(process.env.PERF_BROWSER_CHANNEL ? {channel:process.env.PERF_BROWSER_CHANNEL} : {}), args:['--use-gl=angle', '--use-angle=swiftshader']});
  const page = await browser.newPage({viewport:{width:1440,height:900}, deviceScaleFactor:1});
  try {
    await page.goto(`http://127.0.0.1:${server.address().port}/web/index.html`, {waitUntil:'networkidle'});
    await page.locator('#studio-legacy > summary').click();
    await page.waitForFunction(() => document.querySelector('#observer-message').textContent.includes('courtyard'));
    await page.locator('#observer-benchmark').click();
    await page.waitForFunction(() => localStorage.getItem('aerotrace-observer-frame-cost') !== null);
    const result = await page.evaluate(() => JSON.parse(localStorage.getItem('aerotrace-observer-frame-cost')));
    assert.equal(result.sample_count, 30);
    assert.ok(result.median_ms > 0 && result.p95_ms >= result.median_ms);
    assert.ok(result.geometry.meshes > 0 && result.geometry.vertices > 0);
    assert.ok(result.transfer.some(asset => asset.url.endsWith('/courtyard.json')));
    console.log(`OBSERVER_PERFORMANCE ${JSON.stringify({...result, browser: navigator.userAgent, hardware_concurrency: navigator.hardwareConcurrency})}`);
  } finally { await page.close(); }
});
