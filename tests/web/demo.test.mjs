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
  ]) assert.throws(() => validatePublicDemoBundle(changed));
});
