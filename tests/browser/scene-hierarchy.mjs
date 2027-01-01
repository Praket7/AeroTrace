import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {sceneObjectMap, installHierarchy} from '../../web/scene-hierarchy.mjs';
const description = JSON.parse(await readFile(new URL('../../web/public/scenes/courtyard.json', import.meta.url)));
assert.equal(sceneObjectMap(description).size, description.objects.length);
assert.throws(() => sceneObjectMap({objects: [{id: 'same'}, {id: 'same'}]}), /duplicate/);
class Element {
  constructor() { this.children = []; this.attrs = {}; this.listeners = {}; this.textContent = ''; }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  setAttribute(k, v) { this.attrs[k] = v; }
  addEventListener(k, fn) { this.listeners[k] = fn; }
}
const elements = Object.fromEntries(['scene-objects', 'scene-properties', 'scene-hierarchy-status'].map(id => [id, new Element()]));
const document = {getElementById: id => elements[id], createElement: () => new Element()};
const events = new EventTarget();
globalThis.CustomEvent = class extends Event { constructor(type, options) { super(type); this.detail = options.detail; } };
let selected;
events.addEventListener('scene-selection', event => { selected = event.detail.id; });
const hierarchy = installHierarchy(description, document, events);
const first = description.objects[0];
const button = elements['scene-objects'].children[0].children[0].children[0];
button.listeners.click();
assert.equal(selected, first.id);
assert.equal(button.attrs['aria-pressed'], 'true');
assert.equal(elements['scene-properties'].children[0].children[1].textContent, first.id);
assert.equal(elements['scene-properties'].children[0].children[3].textContent, `${first.center_m.join(', ')} m`);
assert.equal(hierarchy.select('unknown'), false);
const second = description.objects[1];
events.dispatchEvent(new CustomEvent('scene-pick', {detail: {id: second.id}}));
assert.equal(selected, second.id);
assert.equal(button.attrs['aria-pressed'], 'false');
assert.equal(elements['scene-objects'].children[1].children[0].children[0].attrs['aria-pressed'], 'true');
console.log('Scene hierarchy selection passed.');
