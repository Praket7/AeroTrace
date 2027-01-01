import assert from 'node:assert/strict';
import { investigationAt, mountInvestigation } from '../../web/investigation.mjs';

assert.equal(investigationAt(2000).captureId, 'fixture-capture-1');
assert.equal(investigationAt(2001), null);
assert.equal(investigationAt(6000).decision, undefined);
const elements = new Map();
const doc = {getElementById(id) {
  if (!elements.has(id)) elements.set(id, {hidden: false, textContent: '', getContext: () => ({createImageData: () => ({data: new Uint8ClampedArray(16)}), putImageData() {}})});
  return elements.get(id);
}};
const render = mountInvestigation(doc);
const get = id => doc.getElementById(`investigation-${id}`);
render({cursor: 2000});
assert.match(get('frames').textContent, /fixture-capture-1.*fixture-delivery-1/);
assert.match(get('decision').textContent, /Hold position/);
assert.match(get('true').textContent, /1.00, 2.00, -2.00 m/);
assert.equal(get('original').hidden, false);
render({cursor: 6000});
assert.equal(get('original').hidden, true);
assert.match(get('decision').textContent, /No decision/);
assert.match(get('estimated').textContent, /Unavailable/);
assert.match(get('relationship').textContent, /unsupported/);
render({cursor: 2001});
assert.match(get('event').textContent, /No event/);
console.log('investigation fixture and cursor rendering passed');
