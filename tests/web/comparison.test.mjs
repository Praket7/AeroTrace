import test from 'node:test';
import assert from 'node:assert/strict';
import { comparisonAt, comparisonFixture, mountComparison } from '../../web/comparison.mjs';

test('shared time exposes divergent positions and missing exact samples', () => {
  const result = comparisonAt(comparisonFixture, 2000, 2000);
  assert.deepEqual(result.baseline, [2, 0, -3]);
  assert.deepEqual(result.perturbed, [1.2, 1, -3]);
  assert.equal(comparisonAt(comparisonFixture, 1500, 2000).baseline, null);
});

test('shared and independent controls select their own times', () => {
  const elements = {};
  for (const id of ['mode', 'baseline-time', 'perturbed-time', 'baseline-position', 'perturbed-position', 'method', 'baseline-config', 'perturbed-config']) {
    elements[`comparison-${id}`] = {value: '', textContent: '', disabled: false, addEventListener(type, fn) { this[type] = fn; }};
  }
  const get = id => elements[`comparison-${id}`];
  get('mode').value = 'shared'; get('baseline-time').value = '2000'; get('perturbed-time').value = '0';
  mountComparison({getElementById: id => elements[id]});
  assert.equal(get('perturbed-time').disabled, true);
  assert.match(get('perturbed-position').textContent, /2\.0 s · 1\.2, 1\.0, -3\.0 m/);
  get('mode').value = 'independent'; get('mode').change();
  get('perturbed-time').value = '1000'; get('perturbed-time').input();
  assert.equal(get('perturbed-time').disabled, false);
  assert.match(get('baseline-position').textContent, /^2\.0 s/);
  assert.match(get('perturbed-position').textContent, /^1\.0 s/);
  assert.match(get('method').textContent, /Independent/);
});
