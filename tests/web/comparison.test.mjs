import test from 'node:test';
import assert from 'node:assert/strict';
import { comparisonAt, comparisonFixture, comparisonMetric, mountComparison, runDurationMs } from '../../web/comparison.mjs';

test('metrics expose zero baselines, absent samples and inclusive windows', () => {
  assert.equal(comparisonMetric(comparisonFixture, 1).relative, null);
  assert.equal(comparisonMetric(comparisonFixture, 0).relative.toFixed(1), '-57.8');
  const missing = comparisonMetric(comparisonFixture, 0, 4000, 5000);
  assert.deepEqual(missing.baseline, {value: null, count: 0});
  assert.equal(missing.relative, null);
  assert.equal(comparisonMetric(comparisonFixture, 0, 1000, 2000).baseline.count, 2);
});

test('shared time exposes divergent positions and missing exact samples', () => {
  const result = comparisonAt(comparisonFixture, 2000, 2000);
  assert.deepEqual(result.baseline, [2, 0, -3]);
  assert.deepEqual(result.perturbed, [1.2, 1, -3]);
  assert.equal(comparisonAt(comparisonFixture, 1500, 2000).baseline, null);
});

test('shared and independent controls select their own times', () => {
  const elements = {};
  for (const id of ['mode', 'baseline-time', 'perturbed-time', 'baseline-position', 'perturbed-position', 'method', 'baseline-config', 'perturbed-config', 'baseline-clock', 'perturbed-clock', 'north-baseline', 'north-perturbed', 'north-relative', 'east-baseline', 'east-perturbed', 'east-relative']) {
    elements[`comparison-${id}`] = {value: '', textContent: '', disabled: false, addEventListener(type, fn) { this[type] = fn; }};
  }
  const get = id => elements[`comparison-${id}`];
  get('mode').value = 'shared'; get('baseline-time').value = '2000'; get('perturbed-time').value = '0';
  mountComparison({getElementById: id => elements[id]});
  assert.match(get('east-relative').textContent, /Undefined/);
  assert.equal(get('perturbed-time').disabled, true);
  assert.equal(get('baseline-time').max, '2000');
  assert.equal(get('perturbed-time').max, '2000');
  assert.match(get('perturbed-position').textContent, /2\.0 s · 1\.2, 1\.0, -3\.0 m/);
  get('mode').value = 'independent'; get('mode').change();
  get('perturbed-time').value = '1000'; get('perturbed-time').input();
  assert.equal(get('perturbed-time').disabled, false);
  assert.equal(get('baseline-time').max, '3000');
  assert.equal(get('perturbed-time').max, '2000');
  assert.match(get('perturbed-clock').textContent, /0–2\.0 s/);
  assert.match(get('baseline-position').textContent, /^2\.0 s/);
  assert.match(get('perturbed-position').textContent, /^1\.0 s/);
  assert.match(get('method').textContent, /Independent/);
});

test('unequal run durations clamp each clock independently; missing samples stay explicit', () => {
  assert.equal(runDurationMs(comparisonFixture.baseline), 3000);
  assert.equal(runDurationMs(comparisonFixture.perturbed), 2000);
  assert.deepEqual(comparisonAt(comparisonFixture, 2000, 3000).perturbed, null);
});

test('incompatible configuration keys are called out without implying causality', () => {
  const elements = {};
  for (const id of ['mode', 'baseline-time', 'perturbed-time', 'baseline-position', 'perturbed-position', 'method', 'baseline-config', 'perturbed-config', 'baseline-clock', 'perturbed-clock', 'north-baseline', 'north-perturbed', 'north-relative', 'east-baseline', 'east-perturbed', 'east-relative']) elements[`comparison-${id}`] = {value: '', textContent: '', disabled: false, addEventListener(type, fn) { this[type] = fn; }};
  elements['comparison-mode'].value = 'shared';
  const data = structuredClone(comparisonFixture);
  data.perturbed.configKey = 'different-scene / policy-v1';
  mountComparison({getElementById: id => elements[id]}, data);
  assert.match(elements['comparison-method'].textContent, /Configurations differ/);
  assert.match(elements['comparison-method'].textContent, /causal comparison is unsupported/);
});
