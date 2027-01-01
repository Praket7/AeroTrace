import assert from 'node:assert/strict';
import { mountTimeline, recordedViewAt, sampleAt, samples, failureBookmarks, events } from '../../web/timeline.mjs';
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
const element = () => ({children: [], attrs: {}, dataset: {}, setAttribute(k,v) { this.attrs[k] = v; }, insertBefore(child) { this.children.push(child); }, appendChild(child) { this.children.push(child); }, replaceChildren(...children) { this.children = children; }, addEventListener(k,fn) { this[k] = fn; }});
const nodes = Object.fromEntries(['timeline-plot','timeline-selected','timeline-cursor','timeline-choices','failure-bookmarks','event-next','event-previous'].map(id => [id, element()]));
const filters = ['failure','drop','decision'].map(value => Object.assign(element(), {value, checked: true}));
const doc = {getElementById: id => nodes[id], querySelectorAll: () => filters, createElementNS: element, createElement: element};
let selected;
const render = mountTimeline(doc, time => { selected = time; });
assert.equal(nodes['timeline-plot'].children.filter(child => child.attrs.class === 'plot-line').length, 3);
assert.equal(nodes['timeline-plot'].children.filter(child => child.attrs.class === 'plot-event').length, 6);
nodes['timeline-choices'].children[samples.length].click(); assert.equal(selected, 2000);
nodes['timeline-choices'].children[2].click(); assert.equal(selected, 4000);
render({cursorMs: 4000}); assert.match(nodes['timeline-selected'].textContent, /No telemetry sample/);
render({cursorMs: 2000}); assert.match(nodes['timeline-selected'].textContent, /-2.00 m.*policy decision/);
render({cursorMs: 3000}); assert.match(nodes['timeline-selected'].textContent, /No telemetry sample/);
for (const event of [...events, ...failureBookmarks]) {
  const button = nodes['failure-bookmarks'].children.find(item => Number(item.dataset.eventTime) === event.time);
  assert.ok(button); assert.equal(button.type, 'button'); button.click();
  assert.equal(selected, event.time);
  render({cursorMs: selected});
  assert.equal(Number(nodes['timeline-selected'].textContent.match(/^(\d+\.\d+) s/)[1]) * 1000, event.time);
  assert.ok(nodes['timeline-selected'].textContent.includes(event.label));
}
filters.find(filter => filter.value === 'drop').checked = false;
filters.find(filter => filter.value === 'drop').change();
assert.equal(nodes['failure-bookmarks'].children.some(item => item.textContent.includes('drop')), false);
render({cursorMs: 0}); nodes['event-next'].click(); assert.equal(selected, 2000);
render({cursorMs: selected}); nodes['event-previous'].click(); assert.equal(selected, 2000); // no earlier event
filters.find(filter => filter.value === 'drop').checked = true;
filters.find(filter => filter.value === 'drop').change();
render({cursorMs: 4000}); nodes['event-next'].click(); assert.equal(selected, 5000);
console.log('Timeline selection, event markers and missing-sample checks passed');
