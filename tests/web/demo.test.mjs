import test from 'node:test';
import assert from 'node:assert/strict';
import { baselineSample } from '../../web/demo-data.mjs';
import { comparisonFixture } from '../../web/comparison.mjs';
test('walkthrough selects exact fixture samples and converts NED to ENU', () => {
  assert.deepEqual(baselineSample(comparisonFixture.baseline.samples, 2000), {timeMs: 2000, ned: [2, 0, -3], enu: [0, 2, 3]});
  assert.equal(baselineSample(comparisonFixture.baseline.samples, 1500), null);
});
