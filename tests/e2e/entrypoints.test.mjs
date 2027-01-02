import {test, after} from 'node:test';
import assert from 'node:assert/strict';
import {chromium} from 'playwright';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve, extname, sep} from 'node:path';

const root = resolve('dist/public');
const mime = {'.html':'text/html', '.js':'text/javascript', '.mjs':'text/javascript', '.css':'text/css', '.json':'application/json', '.svg':'image/svg+xml'};
let server, browser, nativeRequests = 0;
after(async () => { await browser?.close(); if (server?.listening) await new Promise(r => server.close(r)); });

test('simulation and tools entrypoints work on mobile and desktop without browser errors', async () => {
  server = createServer(async (req, res) => {
    try {
      const pathname = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
      if (pathname === '/favicon.ico') { res.writeHead(204); res.end(); return; }
      if (pathname === '/api/native') {
        nativeRequests++;
        res.writeHead(200, {'content-type':'application/json'});
        res.end(JSON.stringify({camera_generation:0,camera_status:{status:'waiting'},telemetry_status:{status:'waiting'},camera:null,telemetry:null}));
        return;
      }
      const path = resolve(root, '.' + pathname);
      if (!path.startsWith(root + sep)) throw new Error('outside root');
      const file = pathname.endsWith('/') ? resolve(path, 'index.html') : path;
      const bytes = await readFile(file);
      res.writeHead(200, {'content-type': mime[extname(file)] ?? 'application/octet-stream'});
      res.end(bytes);
    } catch { if (!res.headersSent) res.writeHead(404); res.end('Not found'); }
  });
  await new Promise((resolve, reject) => { server.once('error', reject); server.listen(0, '127.0.0.1', resolve); });
  browser = await chromium.launch({headless:true, ...(process.env.REPLAY_BROWSER_EXECUTABLE ? {executablePath:process.env.REPLAY_BROWSER_EXECUTABLE} : {}), ...(process.env.REPLAY_BROWSER_CHANNEL ? {channel:process.env.REPLAY_BROWSER_CHANNEL} : {}), args:['--use-gl=angle','--use-angle=swiftshader']});
  const base = `http://127.0.0.1:${server.address().port}/web/`;
  for (const viewport of [{width:390,height:844},{width:1440,height:900}]) {
    const page = await browser.newPage({viewport});
    const errors = [];
    let intentionalNavigation = false;
    page.on('pageerror', error => errors.push(`pageerror: ${error.message}`));
    page.on('console', message => { if (message.type() === 'error') errors.push(`console: ${message.text()} ${message.location().url}`); });
    page.on('requestfailed', request => {
      const errorText = request.failure()?.errorText;
      if (!(intentionalNavigation && errorText === 'net::ERR_ABORTED')) errors.push(`request: ${request.url()} ${errorText}`);
    });
    page.on('response', response => { if (response.status() >= 400) errors.push(`HTTP ${response.status()} ${response.url()}`); });
    await page.goto(`${base}index.html`, {waitUntil:'domcontentloaded'});
    await page.waitForFunction(() => !document.querySelector('#studio-scene-status')?.textContent.includes('Loading courtyard'));
    assert.equal(await page.locator('#studio-view-title').count(), 1);
    intentionalNavigation = true;
    await page.getByRole('link', {name:'Advanced tools'}).click();
    await page.waitForURL(url => url.pathname.endsWith('/tools.html'));
    intentionalNavigation = false;
    assert.equal(await page.getByRole('heading', {name:'Advanced tools'}).count(), 1);
    intentionalNavigation = true;
    await page.getByRole('link', {name:'← Back to simulation'}).click();
    await page.waitForURL(url => url.pathname.endsWith('/web/'));
    intentionalNavigation = false;
    intentionalNavigation = true;
    await page.goto(`${base}tools.html#calibration-title`, {waitUntil:'domcontentloaded'});
    await page.waitForURL(url => url.pathname.endsWith('/tools.html') && url.hash === '#calibration-title');
    intentionalNavigation = false;
    assert.equal(await page.locator('#calibration-title').count(), 1);
    intentionalNavigation = true;
    await page.getByRole('link', {name:'← Back to simulation'}).click();
    await page.waitForURL(url => url.pathname.endsWith('/web/'));
    intentionalNavigation = false;
    intentionalNavigation = true;
    await page.goto(`${base}tools.html#native-replay-import`, {waitUntil:'domcontentloaded'});
    await page.waitForURL(url => url.pathname.endsWith('/tools.html') && url.hash === '#native-replay-import');
    intentionalNavigation = false;
    assert.equal(await page.locator('#native-replay-import').count(), 1);
    const priorNativeRequests = nativeRequests;
    const nativeResponse = page.waitForResponse(response => new URL(response.url()).pathname === '/api/native');
    intentionalNavigation = true;
    await page.goto(`${base}tools.html?native=enabled`, {waitUntil:'domcontentloaded'});
    await nativeResponse;
    intentionalNavigation = false;
    assert.ok(nativeRequests > priorNativeRequests, 'tools entry URL enables native polling');
    assert.deepEqual(errors, [], `browser errors at ${viewport.width}×${viewport.height}`);
    await page.close();
  }
});
