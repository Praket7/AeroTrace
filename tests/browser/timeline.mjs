import assert from 'node:assert/strict';
import { mountTimeline, recordedViewAt, sampleAt, samples, failureBookmarks } from '../../web/timeline.mjs';
assert.equal(sampleAt(2000), -2);
assert.equal(sampleAt(4000), null);
assert.equal(sampleAt(3000), null);
const recorded = {
  camera: [{time: 1000, value: {frameId: 'c1'}, segment: 0}, {time: 3000, reset: true, segment: 1}, {time: 4000, value: {frameId: 'c2'}, segment: 1}],
  telemetry: [{time: 1000, value: {z: -2}, segment: 0}],
  policy: [{time: 2000, value: {decision: 'hold'}, segment: 0}],
};
assert.equal(recordedViewAt(2500, recorded, 2000).camera.value.frameId, 'c1');
assert.equal(recordedViewAt(3500, recorded, 2000).camera.status, 'missing');
assert.equal(recordedViewAt(4500, recorded, 2000).camera.value.frameId, 'c2');
assert.equal(recordedViewAt(4500, recorded, 2000).telemetry.status, 'missing');
assert.equal(recordedViewAt(1500, recorded, 2000).policy.status, 'missing');
assert.equal(sampleAt(0, [{time: 0, value: NaN}]), null);
const element = () => ({children: [], attrs: {}, setAttribute(k,v) { this.attrs[k] = v; }, insertBefore(child) { this.children.push(child); }, appendChild(child) { this.children.push(child); }, addEventListener(k,fn) { this[k] = fn; }});
const nodes = Object.fromEntries(['timeline-plot','timeline-selected','timeline-cursor','timeline-choices','failure-bookmarks'].map(id => [id, element()]));
const doc = {getElementById: id => nodes[id], createElementNS: element, createElement: element};
let selected;
const render = mountTimeline(doc, time => { selected = time; });
assert.equal(nodes['timeline-plot'].children.filter(child => child.attrs.class === 'plot-line').length, 3);
assert.equal(nodes['timeline-plot'].children.filter(child => child.attrs.class === 'plot-event').length, 5);
nodes['timeline-choices'].children[samples.length].click(); assert.equal(selected, 2000);
nodes['timeline-choices'].children[2].click(); assert.equal(selected, 4000);
render({cursorMs: 4000}); assert.match(nodes['timeline-selected'].textContent, /No telemetry sample/);
render({cursorMs: 2000}); assert.match(nodes['timeline-selected'].textContent, /-2.00 m.*policy decision/);
render({cursorMs: 3000}); assert.match(nodes['timeline-selected'].textContent, /No telemetry sample/);
for (const [index, event] of failureBookmarks.entries()) {
  nodes['failure-bookmarks'].children[index].click();
  assert.equal(selected, event.time);
  render({cursorMs: selected});
  assert.match(nodes['timeline-selected'].textContent, /No telemetry sample/);
  assert.ok(nodes['timeline-selected'].textContent.includes(event.label));
}
console.log('Timeline selection, event markers and missing-sample checks passed');
