import { test, after } from 'node:test';
import assert from 'node:assert/strict';
import { chromium } from 'playwright';
import { createServer } from 'node:http';
import { readFile, mkdir } from 'node:fs/promises';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { tmpdir } from 'node:os';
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
  browser = await chromium.launch({headless: true, ...(process.env.REPLAY_BROWSER_EXECUTABLE ? {executablePath: process.env.REPLAY_BROWSER_EXECUTABLE} : {}), ...(process.env.REPLAY_BROWSER_CHANNEL ? {channel: process.env.REPLAY_BROWSER_CHANNEL} : {}), args: ['--use-gl=angle', '--use-angle=swiftshader']});
  const page = await browser.newPage({viewport: {width: 1440, height: 900}, deviceScaleFactor: 1});
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => { if (message.type() === 'error') errors.push(`console: ${message.text()}`); });
  page.on('requestfailed', request => errors.push(`${request.method()} ${request.url()}: ${request.failure()?.errorText}`));
  page.on('response', response => { if (response.status() >= 400) errors.push(`HTTP ${response.status()} ${response.url()}`); });
  const screenshot = name => page.screenshot({path: `${artifacts}/${name}.png`, fullPage: true});
  const seek = async value => page.locator('#playback-seek').evaluate((el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); }, value);
  try {
    await page.goto(`http://127.0.0.1:${server.address().port}/web/index.html`, {waitUntil: 'domcontentloaded', timeout: 60000});
    await page.waitForFunction(() => !document.querySelector('#studio-scene-status')?.textContent.includes('Loading courtyard'), null, {timeout: 10000});
    assert.match(await page.locator('#studio-scene-status').innerText(), /synthetic preview/i,
      '3D qualification requires a working WebGL2 renderer; a reported unsupported renderer is a failed 3D gate');
    assert.equal(await page.locator('#studio-scene').evaluate(canvas => Boolean(canvas.getContext('webgl2'))), true,
      'the visible workstation scene must have a live WebGL2 context');
    assert.match(await page.locator('.studio-preview-label').innerText(), /synthetic preview/i);
    assert.equal(await page.locator('.studio-tree').evaluate(el => el.open), false, 'scene hierarchy starts collapsed');
    await page.locator('.studio-tree > summary').click();
    assert.equal(await page.locator('.studio-tree').evaluate(el => el.open), true, 'scene hierarchy opens from its accessible summary');
    await page.locator('.studio-tree > summary').click();
    await page.locator('.studio-tools-menu > summary').click();
    await page.locator('[data-studio-nav="logs"]').first().click();
    assert.equal(await page.locator('#studio-legacy').evaluate(el => el.open), true,
      'visible Logs navigation opens the detailed workspace');
    assert.equal(await page.locator('.timeline').isVisible(), true,
      'the detailed timeline must be visible before its contents are inspected');
    assert.equal(await page.locator('.ulog-inspector').isVisible(), true,
      'the Logs destination must be visible');
    assert.match(await page.locator('.studio-preview-label').innerText(), /synthetic preview/i);
    assert.equal(await page.locator('#playback-status').innerText(), 'Paused synthetic fixture');
    // Enter Logs before reading or activating detailed timeline evidence.
    // Usability task: inspect a failed mission bookmark without treating its
    // illustrative label as a detected outcome or linked cause.
    assert.match(await page.locator('.timeline-track').innerText(), /illustrative labels only.*not detected outcomes.*no linked cause or run data/i);
    await page.locator('#failure-bookmarks button').filter({hasText: 'Synthetic tracking loss'}).click();
    assert.match(await page.locator('#playback-time').innerText(), /4\.00 \/ 10\.00 s/);
    assert.match(await page.locator('#timeline-selected').innerText(), /No telemetry sample at cursor.*Synthetic tracking loss/);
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
    await page.locator('.studio-tools-menu > summary').click();
    await page.locator('.studio-tools-popover [data-studio-nav="policies"]').click();
    assert.equal(await page.locator('.investigation').isVisible(), true,
      'visible Policies navigation opens the detailed investigation panel');
    assert.equal(await page.locator('.comparison').isVisible(), true,
      'comparison evidence must be visible before its contents are inspected');
    await seek('0');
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

    const localBundle = await mkdtemp(`${tmpdir()}/aerotrace-native-replay-`);
    try {
      const put = async (path, data) => { const target = `${localBundle}/${path}`; await mkdir(target.slice(0, target.lastIndexOf('/')), {recursive:true}); await writeFile(target, data); return {path, sha256:createHash('sha256').update(data).digest('hex')}; };
      const first = Buffer.from([255,0,0,17,0,255,0,17]);
      const second = Buffer.from([0,0,255,17,255,255,0,17]);
      const frameHash = data => createHash('sha256').update(data).digest('hex');
      const firstPath = 'camera/first.bin', secondPath = 'camera/second.bin';
      const index = Buffer.from(JSON.stringify([
        {path:firstPath,clock:'gazebo_sim_time_ns',source_time_ns:1000000000,encoding:'rgb8',width_px:1,height_px:2,step_bytes:4,frame_id:'native-cam-a',sha256:frameHash(first)},
        {path:secondPath,clock:'gazebo_sim_time_ns',source_time_ns:2000000000,encoding:'rgb8',width_px:1,height_px:2,step_bytes:4,frame_id:'native-cam-b',sha256:frameHash(second)}
      ]));
      const inventory = [await put(firstPath,first), await put(secondPath,second), await put('camera-index.json',index)];
      inventory.push(await put('native-telemetry.jsonl', Buffer.from(`${JSON.stringify({source_clock:'px4_boot_ms',source_time_ms:1000,position_m:[1,2,3],velocity_m_s:[0,0,0],frame:'NED',simulation_time_mapping:{status:'unavailable',reason:'no verified mapping'}})}\n`)));
      inventory.push(await put('policy-events.jsonl', Buffer.from(`${JSON.stringify({kind:'policy',timestamp_utc:'2027-01-01T00:00:00Z',response:{decision:'hold'}})}\n`)));
      inventory.push(await put('native-mission-evidence.json', Buffer.from(JSON.stringify({decisions:[{input_frame_id:'native-cam-a',frame_source_time_ns:1000000000,phase:'takeoff'}],observed_transitions:[{transition:'takeoff_altitude_reached',telemetry_source_time_ms:1000}]}))));
      await writeFile(`${localBundle}/bundle.json`, JSON.stringify({schema_version:1,artifacts:inventory}));
      // Hold the digest briefly so the browser UI's progress and cancel controls
      // are observable in a deterministic page-level run.
      await page.addInitScript(() => {
        const digest = crypto.subtle.digest.bind(crypto.subtle);
        crypto.subtle.digest = (...args) => new Promise((resolve, reject) => setTimeout(() => digest(...args).then(resolve, reject), 180));
      });
      await page.reload({waitUntil:'domcontentloaded', timeout:10000});
      await page.waitForFunction(() => document.querySelector('#studio-scene-status')?.textContent.includes('synthetic preview'), null, {timeout:10000});
      await page.locator('#native-replay-entry').click();
      assert.equal(await page.locator('#native-replay-import').isVisible(), true,
        'visible Import native replay entry opens the folder import controls');
      await page.locator('#native-replay-import').setInputFiles(localBundle);
      await page.waitForFunction(() => document.querySelector('#native-replay-status').textContent.startsWith('Verifying '), null, {timeout:5000});
      await page.locator('#native-replay-cancel').click();
      await page.waitForFunction(() => document.querySelector('#native-replay-status').textContent.includes('Import cancelled'), null, {timeout:5000});
      await page.locator('#native-replay-import').setInputFiles(localBundle);
      await page.waitForFunction(() => document.querySelector('#native-replay-status').textContent.includes('Verified 2 native camera frames'));
      await page.waitForFunction(() => document.querySelector('#native-camera-id').textContent === 'native-cam-a' &&
        document.querySelector('#native-camera-status').textContent === 'Displayed verified replay frame');
      assert.match(await page.locator('#native-camera-id').innerText(), /native-cam-a/);
      assert.match(await page.locator('#timeline-native-data').innerText(), /Policy decisions · takeoff \(1000000000 ns · gazebo_sim_time_ns\)/);
      await seek('1000');
      await page.waitForFunction(() => document.querySelector('#native-camera-id').textContent === 'native-cam-b' &&
        document.querySelector('#native-camera-status').textContent === 'Displayed verified replay frame');
      assert.deepEqual(await page.locator('#native-camera-image').evaluate(canvas => [...canvas.getContext('2d').getImageData(0,0,1,1).data]), [0,0,255,255]);
      assert.match(await page.locator('#native-telemetry-clock').innerText(), /px4_boot_ms → gazebo_sim_time_ns has no verified mapping/);
      assert.equal(await page.locator('#replay-source-label').innerText(), 'NATIVE CAMERA · SOURCE DATA');
      assert.match(await page.locator('#timeline-native-data').innerText(), /no mission decision references this verified frame/);
      assert.equal(await page.locator('#timeline-plot .plot-sample').count(), 0);
      await seek('0');
      await page.waitForFunction(() => document.querySelector('#native-camera-id').textContent === 'native-cam-a' &&
        document.querySelector('#native-camera-status').textContent === 'Displayed verified replay frame');
      assert.match(await page.locator('#native-camera-id').innerText(), /native-cam-a/);
      await page.locator('#playback-play').click();
      await page.waitForFunction(() => document.querySelector('#native-camera-id').textContent === 'native-cam-b' &&
        document.querySelector('#native-camera-status').textContent === 'Displayed verified replay frame', null, {timeout:3000});
      await page.locator('#native-replay-return').click();
      assert.equal(await page.locator('#replay-source-label').innerText(), 'SYNTHETIC FIXTURE');
      assert.equal(await page.getByRole('slider', {name:'Seek fixture simulation time'}).count(), 1);
      await page.locator('#native-replay-import').setInputFiles(localBundle);
      await page.waitForFunction(() => document.querySelector('#native-replay-status').textContent.includes('Verified 2 native camera frames'));
      const policyPath = `${localBundle}/policy-events.jsonl`;
      const policyGood = await readFile(policyPath);
      const policyBad = Buffer.from('not json\n');
      await writeFile(policyPath, policyBad);
      inventory.find(item => item.path === 'policy-events.jsonl').sha256 = createHash('sha256').update(policyBad).digest('hex');
      await writeFile(`${localBundle}/bundle.json`, JSON.stringify({schema_version:1,artifacts:inventory}));
      await page.locator('#native-replay-import').setInputFiles(localBundle);
      await page.waitForFunction(() => document.querySelector('#native-replay-status').textContent.includes('Invalid JSONL in policy-events.jsonl'));
      await writeFile(policyPath, policyGood);
    } finally { await rm(localBundle,{recursive:true,force:true}); }
    assert.deepEqual(errors, [], `Browser errors: ${errors.join('\n')}`);
  } catch (error) {
    await screenshot('failure').catch(() => {});
    throw error;
  } finally { await page.close(); }
});

test('public demo loads a labeled local recording, selects samples and rejects invalid input without page errors', async () => {
  if (!browser) browser = await chromium.launch({headless:true,
    ...(process.env.REPLAY_BROWSER_EXECUTABLE ? {executablePath:process.env.REPLAY_BROWSER_EXECUTABLE} : {}),
    ...(process.env.REPLAY_BROWSER_CHANNEL ? {channel:process.env.REPLAY_BROWSER_CHANNEL} : {}),
    args:['--use-gl=angle','--use-angle=swiftshader']});
  const page = await browser.newPage({viewport: {width: 1280, height: 900}});
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => { if (message.type() === 'error') errors.push(`console: ${message.text()}`); });
  page.on('requestfailed', request => errors.push(`${request.method()} ${request.url()}: ${request.failure()?.errorText}`));
  page.on('response', response => { if (response.status() >= 400) errors.push(`HTTP ${response.status()} ${response.url()}`); });
  const inputDir = await mkdtemp(`${tmpdir()}/aerotrace-public-demo-`);
  const recording = resolve(inputDir, 'synthetic-recording.json');
  const invalid = resolve(inputDir, 'invalid-recording.json');
  try {
    await writeFile(recording, JSON.stringify({schema_version:1, evidence_kind:'recorded',
      provenance:{recording_id:'chromium-local-synthetic-01',source_url:'https://example.org/fixture'},
      rights:{license:'CC BY 4.0',redistribution:'Fixture only; synthetic test data'},
      samples:[[0,[0,0,-3]],[1250,[4,2,-5]]]}));
    await writeFile(invalid, '{ invalid json');
    await page.goto(`http://127.0.0.1:${server.address().port}/web/demo.html`, {waitUntil:'domcontentloaded',timeout:10000});
    await page.waitForFunction(() => document.querySelector('#demo-status')?.textContent.includes('Synthetic observer ready'), null, {timeout:10000});
    await page.locator('#demo-bundle').setInputFiles(recording);
    await page.waitForFunction(() => document.querySelector('#demo-status')?.textContent.includes('chromium-local-synthetic-01'));
    assert.match(await page.locator('#demo-provenance').innerText(), /2 local-NED samples/);
    await page.locator('#demo-time').evaluate(el => { el.value='1'; el.dispatchEvent(new Event('input',{bubbles:true})); });
    assert.match(await page.locator('#demo-position').innerText(), /4, 2, -5 m local NED/);
    await page.locator('#demo-bundle').setInputFiles(invalid);
    await page.waitForFunction(() => document.querySelector('#demo-status')?.textContent.includes('Recorded bundle rejected'));
    assert.match(await page.locator('#demo-status').innerText(), /Active data: synthetic fallback/);
    assert.deepEqual(errors, [], `Browser errors: ${errors.join('\n')}`);
  } finally {
    await page.close();
    await rm(inputDir,{recursive:true,force:true});
  }
});
