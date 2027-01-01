import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {summarizeUlog} from '../../web/ulog-inspector.mjs';

const fixture = JSON.parse(await readFile('fixtures/ulog-summary-synthetic.json', 'utf8'));

test('summarizes recorded ULog topics, provenance, reset changes and missing data', () => {
  const result = summarizeUlog(fixture);
  assert.deepEqual(result.topics.map(item => [item.topic, item.instance, item.samples.length]), [
    ['vehicle_local_position', 0, 2], ['vehicle_attitude', 0, 1],
    ['vehicle_rates_setpoint', 0, 1], ['vehicle_status', 'events', 1],
  ]);
  assert.equal(result.provenance.clock, 'px4_boot_us_unaligned');
  assert.deepEqual(result.resets, [{topic: 'vehicle_local_position', instance: 0, timestamp_us: 1100000, field: 'xy_reset_counter', from: 0, to: 1}]);
  assert.equal(result.missingData.recorded_dropout_count, 1);
  assert.ok(result.warnings.includes('actuator_outputs topic missing or empty'));
});

test('rejects unrelated or malformed JSON', () => {
  assert.throws(() => summarizeUlog({source: 'recorded_ulog'}), /Expected a privacy-filtered/);
  assert.throws(() => summarizeUlog(null), /Expected a privacy-filtered/);
});
