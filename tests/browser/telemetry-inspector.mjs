import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {renderTelemetry, evaluateSpeedEnvelope} from '../../web/telemetry-inspector.mjs';
const sample = JSON.parse(readFileSync(new URL('../../fixtures/telemetry-inspector-synthetic.json', import.meta.url)));
const elements = Object.fromEntries(['telemetry-status', 'telemetry-source', 'telemetry-clock', 'telemetry-position', 'telemetry-velocity', 'telemetry-attitude', 'sim-clock', 'telemetry-envelope-status', 'telemetry-envelope-detail'].map(id => [id, {textContent: ''}]));
const document = {getElementById: id => elements[id]};
renderTelemetry(document, sample);
assert.equal(elements['telemetry-position'].textContent, '3.00, -2.00, -4.00 m');
assert.equal(elements['telemetry-velocity'].textContent, '0.50, 0.00, -0.25 m/s');
assert.equal(elements['telemetry-attitude'].textContent, '0.10, -0.20, 0.30 rad');
assert.equal(elements['sim-clock'].textContent, '1200 ms sim');
assert.match(elements['telemetry-source'].textContent, /Synthetic fixture/);
renderTelemetry(document, {...sample, simTimeMs: -1, position: null, velocity: {...sample.velocity, values: [0, NaN, 1]}, attitude: {...sample.attitude, frame: 'unknown'}});
for (const id of ['telemetry-clock', 'sim-clock', 'telemetry-position', 'telemetry-velocity', 'telemetry-attitude']) assert.equal(elements[id].textContent, '—');
renderTelemetry(document, null);
assert.equal(elements['telemetry-status'].textContent, 'Unavailable');
assert.equal(elements['telemetry-source'].textContent, '—');
renderTelemetry(document, {...sample, source: ''});
assert.equal(elements['telemetry-position'].textContent, '—');
console.log('Telemetry fixture, independent unavailable fields and clearing passed.');

assert.equal(evaluateSpeedEnvelope(sample).status, 'Violation');
const atSpeed = speed => ({...sample, velocity: {frame: 'local_ned_m_s', values: [speed, 0, 0]}});
assert.equal(evaluateSpeedEnvelope(atSpeed(0.49)).status, 'Within limit');
assert.equal(evaluateSpeedEnvelope(atSpeed(0.5)).status, 'Within limit');
assert.equal(evaluateSpeedEnvelope(atSpeed(0.51)).status, 'Violation');
assert.equal(evaluateSpeedEnvelope(atSpeed(0.49)).status, 'Within limit');
for (const invalid of [null, {...sample, source: ''}, {...sample, velocity: null}, {...sample, velocity: {frame: 'wrong', values: [1, 0, 0]}}, {...sample, velocity: {frame: 'local_ned_m_s', values: [NaN, 0, 0]}}, {...sample, envelope: null}, {...sample, envelope: {maxSpeedMps: -1, source: 'fixture'}}, {...sample, envelope: {maxSpeedMps: 1, source: ''}}]) {
  assert.equal(evaluateSpeedEnvelope(invalid).status, 'Unavailable');
}
renderTelemetry(document, sample);
assert.equal(elements['telemetry-envelope-status'].textContent, 'Violation');
assert.match(elements['telemetry-envelope-detail'].textContent, /Synthetic fixture threshold/);
renderTelemetry(document, {...sample, velocity: null});
assert.equal(elements['telemetry-envelope-status'].textContent, 'Unavailable');
assert.match(elements['telemetry-envelope-detail'].textContent, /Speed unavailable/);
renderTelemetry(document, null);
assert.equal(elements['telemetry-envelope-detail'].textContent, 'Threshold unavailable');
console.log('Synthetic envelope crossings, provenance and unavailable states passed.');
