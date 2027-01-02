import test from 'node:test';
import assert from 'node:assert/strict';
import { baselineSample, validatePublicDemoBundle } from '../../web/demo-data.mjs';
import { comparisonFixture } from '../../web/comparison.mjs';
test('walkthrough selects exact fixture samples and converts NED to ENU', () => {
  assert.deepEqual(baselineSample(comparisonFixture.baseline.samples, 2000), {timeMs: 2000, ned: [2, 0, -3], enu: [0, 2, 3]});
  assert.equal(baselineSample(comparisonFixture.baseline.samples, 1500), null);
});
const recorded = {schema_version: 1, evidence_kind: 'recorded', provenance: {recording_id: 'flight-42', source_url: 'https://example.org/flight-42'}, rights: {license: 'CC BY 4.0', redistribution: 'redistribution permitted with attribution'}, samples: [[100, [1, 2, -3]], [200, [2, 3, -4]]]};
test('public recorded bundle requires provenance, rights and ordered local-NED samples', () => {
  assert.equal(validatePublicDemoBundle(recorded).recordingId, 'flight-42');
  for (const changed of [
    {...recorded, evidence_kind: 'synthetic'},
    {...recorded, provenance: {...recorded.provenance, source_url: 'http://example.org'}},
    {...recorded, rights: {...recorded.rights, license: ''}},
    {...recorded, samples: [[200, [1, 2, 3]], [200, [2, 3, 4]]]},
    {...recorded, samples: [[100, [1, 2, NaN]]]},
    {...recorded, samples: [[-1, [1, 2, 3]]]},
    {...recorded, provenance: {...recorded.provenance, source_url: 'https://user:pass@example.org/flight'}},
    {...recorded, provenance: {...recorded.provenance, recording_id: 'x'.repeat(201)}},
    {...recorded, rights: {...recorded.rights, redistribution: 'x'.repeat(1001)}},
    {...recorded, samples: Array(100001).fill([0, [0, 0, 0]])},
  ]) assert.throws(() => validatePublicDemoBundle(changed));
});

test('public demo walkthrough links to ordered, labeled steps and keyboard controls', async () => {
  const { readFile } = await import('node:fs/promises');
  const html = await readFile(new URL('../../web/demo.html', import.meta.url), 'utf8');
  const styles = await readFile(new URL('../../web/styles.css', import.meta.url), 'utf8');
  const targets = [...html.matchAll(/<a href="#([^"]+)">/g)].map(match => match[1]);
  for (const target of targets) assert.match(html, new RegExp(`id="${target}"`));
  assert.deepEqual(targets.slice(0, 4), ['demo-content', 'demo-start', 'policy-failure', 'replay-evidence']);
  assert.ok(html.indexOf('id="policy-failure"') < html.indexOf('id="replay-evidence"'));
  assert.match(html, /<nav aria-label="Demo walkthrough">/);
  assert.match(html, /Guided synthetic comparison demo/);
  assert.match(html, /Return to the live workstation/);
  assert.match(html, /index\.html\?live=preview/);
  assert.match(html, /Guided synthetic comparison demo/);
  assert.match(html, /id="comparison-perturbed-config"/);
  assert.match(html, /id="demo-time"[^>]*type="range"/);
  assert.match(html, /id="demo-position" aria-live="polite"/);
  assert.match(styles, /:focus-visible\{outline:3px solid #[0-9a-f]{6};outline-offset:3px\}/i);
});

test('local importer has bounded reads, latest-selection-wins and truthful rejection recovery', async () => {
  const { readFile } = await import('node:fs/promises');
  const source = await readFile(new URL('../../web/demo.mjs', import.meta.url), 'utf8');
  assert.match(source, /file\.size > fileLimit/);
  assert.match(source, /selection !== importSelection/);
  assert.match(source, /stopPlayback\(\)/);
  assert.match(source, /samples = fallbackSamples; activeSource = 'Synthetic fallback'/);
  assert.match(source, /Active data: synthetic fallback/);
  assert.match(source, /Browser-local file/);
});
