import assert from 'node:assert/strict';
import {test} from 'node:test';
import {readFile} from 'node:fs/promises';

test('hosted mode hides preview and synthetic timeline while wiring live position state', async () => {
  const source = await readFile(new URL('../../web/hosted-live.mjs', import.meta.url), 'utf8');
  const styles = await readFile(new URL('../../web/studio.css', import.meta.url), 'utf8');
  assert.match(source, /preview\.hidden = true/);
  assert.match(source, /createPositionView\(el\('native-position-canvas'\), positionWrap\)/);
  assert.match(source, /positionView\?\.update\(validPosition \? t\.position_m : null, validPosition \? 'live' : 'unavailable'\)/);
  assert.match(source, /positionView\?\.update\(null, 'offline'\)/);
  assert.match(source, /'hosted-live-mode'/);
  assert.match(styles, /\.hosted-live-mode #native-preview-toggle,\.hosted-live-mode \.studio-timeline\{display:none\}/);
  assert.match(source, /mode !== 'preview'/, 'local preview query remains available');
  assert.match(source, /experience !== 'demo'/, 'public synthetic demo does not start the hosted live poller');
  assert.match(source, /Camera intrinsics unavailable/);
  assert.match(source, /World registration unavailable/);
  assert.match(source, /cameraInfo\.width_px === data\.image\.width_px/);
  const html = await readFile(new URL('../../web/index.html', import.meta.url), 'utf8');
  assert.match(html, /id="studio-preview-cta" class="studio-demo-cta" href="\.\/index\.html\?mode=demo">▶ Run demo/);
  assert.match(source, /mode === 'preview'[\s\S]*?cta\.hidden = true[\s\S]*?links\.hidden = false/);
  assert.match(html, /id="studio-preview-links"[\s\S]*?href="\.\/index\.html">Live view[\s\S]*?href="\.\/demo\.html">Guided comparison/);
  assert.match(html, /workspace source: synthetic fixture/i);
  assert.match(html, /id="native-replay-entry"[^>]*href="\.\/tools\.html#native-replay-import"/);
  assert.match(html, /id="studio-timeline-source">Synthetic preview · modeled values/);
  assert.match(html, /id="studio-timeline-source"/);
});
