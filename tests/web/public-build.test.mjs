import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile, stat} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const root = resolve('dist/public');
const assets = ['web/studio.mjs', 'web/studio.css', 'web/reference-courtyard.mjs',
  'scene/reference-materials/manifest.json', 'scene/reference-materials/courtyard_weathering.jpg',
  'scene/reference-materials/concrete_floor_diffuse.jpg', 'scene/reference-materials/concrete_floor_nor_gl.jpg',
  'scene/reference-materials/concrete_floor_rough.jpg', 'scene/reference-materials/asphalt_01_diffuse.jpg',
  'scene/reference-materials/asphalt_01_nor_gl.jpg', 'scene/reference-materials/asphalt_01_rough.jpg', 'web/', 'web/styles.css', 'web/workstation.js', 'web/observer.mjs',
  'web/observer-scene.mjs', 'web/observer-quality.mjs', 'web/scene-hierarchy.mjs',
  'web/policy-camera.mjs', 'web/telemetry-inspector.mjs', 'web/playback.mjs',
  'web/timeline.mjs', 'web/investigation.mjs', 'web/comparison.mjs', 'web/ulog-inspector.mjs',
  'fixtures/ulog-summary-synthetic.json',
  'web/public/scenes/courtyard.json', 'web/favicon.svg', 'fixtures/policy-camera-delivered.json',
  'scene/manifests/courtyard.json',
  'web/public/scenarios/index.json', 'web/public/scenarios/courtyard-props-v1/42/browser-scene.json',
  'web/public/scenarios/courtyard-props-v1/43/preset-report.json',
  'fixtures/telemetry-inspector-synthetic.json', 'tests/fixtures/synthetic_run/telemetry.jsonl',
  'node_modules/three/build/three.module.js', 'node_modules/three/build/three.core.js',
  'node_modules/three/examples/jsm/controls/OrbitControls.js', 'node_modules/three/LICENSE',
  'docs/motion-regression.md', 'docs/projection-calibration.md', 'docs/baseline-mission.md', 'docs/public-demo-bundle.md', 'docs/PRD.md'];

test('static build serves its local dependencies and reports missing scene data', async () => {
  const server = createServer(async (req, res) => {
    try {
      const path = resolve(root, '.' + new URL(req.url, 'http://localhost').pathname.replace(/^\/prefix/, ''));
      if (!path.startsWith(root + '/')) throw Error('invalid path');
      const file = (await stat(path)).isDirectory() ? `${path}/index.html` : path;
      res.end(await readFile(file));
    } catch { res.writeHead(404).end('missing'); }
  });
  await new Promise(done => server.listen(0, '127.0.0.1', done));
  const base = `http://127.0.0.1:${server.address().port}/prefix/`;
  try {
    for (const asset of assets) assert.equal((await fetch(base + asset)).status, 200, asset);
    const sourceManifest = await readFile('scene/manifests/courtyard.json');
    const builtManifest = await readFile(resolve(root, 'scene/manifests/courtyard.json'));
    const publicAssets = JSON.parse(await readFile('scene/manifests/public-assets.json', 'utf8'));
    const declaration = publicAssets.files.find(asset => asset.path === 'scene/manifests/courtyard.json');
    assert.ok(declaration, 'courtyard source manifest has a public provenance record');
    assert.equal(createHash('sha256').update(sourceManifest).digest('hex'), declaration.sha256);
    assert.deepEqual(builtManifest, sourceManifest, 'build includes the exact source manifest bytes');
    assert.equal((await fetch(base + 'web/public/scenes/missing.json')).status, 404);
    const html = await (await fetch(base + 'web/')).text();
    const demoHtml = await (await fetch(base + 'web/demo.html')).text();
    assert.match(html, /<link rel="icon" type="image\/svg\+xml" href="favicon\.svg">/);
    assert.match(demoHtml, /<link rel="icon" type="image\/svg\+xml" href="favicon\.svg">/);
    assert.match(await (await fetch(base + 'web/favicon.svg')).text(), /<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg"/);
    assert.match(html, /synthetic preview/i);
    assert.match(html, /Visual study|studio-scene-status/);
    assert.match(html, /<a[^>]*href="\.\/tools\.html"[^>]*>[^<]*<i[^>]*><\/i>\s*Advanced tools<\/a>/i);
    const toolsHtml = await (await fetch(base + 'web/tools.html')).text();
    assert.match(toolsHtml, /<h1>Advanced tools<\/h1>/i);
    assert.match(toolsHtml, /SYNTHETIC FIXTURE/i);
    const presetIndex = JSON.parse(await readFile(resolve(root, 'web/public/scenarios/index.json'), 'utf8'));
    assert.deepEqual(presetIndex.seeds, [42, 43]);
    const status = {textContent: ''};
    const observer = {textContent: ''};
    globalThis.document = {getElementById: id => id === 'scene-hierarchy-status' ? status : observer};
    const originalFetch = globalThis.fetch;
    let missingAsset = 'scene';
    globalThis.fetch = url => {
      const pathname = new URL(String(url), base).pathname;
      if (pathname.endsWith('/public/scenes/courtyard.json')) return originalFetch(base + (missingAsset === 'scene' ? 'web/public/scenes/missing.json' : 'web/public/scenes/courtyard.json'));
      if (pathname.endsWith('/scene/manifests/courtyard.json')) return originalFetch(base + (missingAsset === 'views' ? 'scene/manifests/missing.json' : 'scene/manifests/courtyard.json'));
      if (pathname.endsWith('/telemetry.jsonl')) return originalFetch(base + 'tests/fixtures/synthetic_run/telemetry.jsonl');
      throw new Error(`Unexpected observer fetch: ${pathname}`);
    };
    try {
      await import(pathToFileURL(resolve(root, 'web/scene-hierarchy.mjs')));
      await new Promise(done => setTimeout(done, 100));
      assert.match(status.textContent, /Scene hierarchy unavailable/);
      assert.deepEqual(await readFile(resolve(root, 'web/observer.mjs')), await readFile('web/observer.mjs'));
      const observerModule = pathToFileURL(resolve('web/observer.mjs')).href;
      await import(`${observerModule}?missing-scene`);
      assert.equal(observer.textContent, 'Observer unavailable: Observer scene could not be loaded. Check the static deployment assets and reload.');
      missingAsset = 'views';
      observer.textContent = '';
      await import(`${observerModule}?missing-authored-views`);
      assert.equal(observer.textContent, 'Observer unavailable: Authored observer views could not be loaded. Check the static deployment assets and reload.');
    } finally { globalThis.fetch = originalFetch; delete globalThis.document; }
  } finally { await new Promise(done => server.close(done)); }
});
