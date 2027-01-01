import assert from 'node:assert/strict';
import { mountTimeline, sampleAt, samples, failureBookmarks } from '../../web/timeline.mjs';
assert.equal(sampleAt(2000), -2);
assert.equal(sampleAt(4000), null);
assert.equal(sampleAt(3000), null);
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
render({cursor: 4000}); assert.match(nodes['timeline-selected'].textContent, /No telemetry sample/);
render({cursor: 2000}); assert.match(nodes['timeline-selected'].textContent, /-2.00 m.*policy decision/);
render({cursor: 3000}); assert.match(nodes['timeline-selected'].textContent, /No telemetry sample/);
for (const [index, event] of failureBookmarks.entries()) {
  nodes['failure-bookmarks'].children[index].click();
  assert.equal(selected, event.time);
  render({cursor: selected});
  assert.match(nodes['timeline-selected'].textContent, /No telemetry sample/);
  assert.ok(nodes['timeline-selected'].textContent.includes(event.label));
}
console.log('Timeline selection, event markers and missing-sample checks passed');
