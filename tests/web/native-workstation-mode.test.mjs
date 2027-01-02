import assert from 'node:assert/strict';
import {test} from 'node:test';

async function loadMode(url) {
  const calls = {fetch: 0, intervals: []};
  const nodes = new Map();
  globalThis.document = {getElementById: id => {
    if (!nodes.has(id)) nodes.set(id, {textContent: '', hidden: false});
    return nodes.get(id);
  }};
  globalThis.window = {};
  globalThis.fetch = async () => { calls.fetch++; throw new Error('offline fixture'); };
  globalThis.setInterval = (_fn, ms) => calls.intervals.push(ms);
  await import(url);
  await new Promise(resolve => setImmediate(resolve));
  return {calls, nodes};
}

test('static mode never polls the absent native endpoint', async () => {
  const {calls, nodes} = await loadMode('../../web/native-workstation.mjs?case=static');
  assert.equal(calls.fetch, 0);
  assert.deepEqual(calls.intervals, []);
  assert.equal(nodes.has('native-camera-status'), false);
});

test('explicit native mode polls and preserves disconnected states on failure', async () => {
  const {calls, nodes} = await loadMode('../../web/native-workstation.mjs?native=enabled&case=enabled');
  assert.equal(calls.fetch, 1);
  assert.deepEqual(calls.intervals, [500]);
  assert.equal(nodes.get('native-camera-status').textContent, 'disconnected');
  assert.equal(nodes.get('telemetry-status').textContent, 'disconnected');
});
