const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function button(id) {
  const attrs = { 'aria-expanded': 'false', 'aria-controls': `${id}-panel` };
  return { getAttribute: key => attrs[key], setAttribute: (key, value) => { attrs[key] = value; }, addEventListener: (event, fn) => { assert.equal(event, 'click'); attrs.click = fn; }, click: () => attrs.click() };
}
const buttons = [button('scene'), button('inspector')];
const panels = Object.fromEntries(['scene-panel', 'inspector-panel'].map(id => [id, { open: false, classList: { toggle(name, active) { assert.equal(name, 'is-open'); panels[id].open = active; } } }]));
const document = { querySelectorAll: () => buttons, getElementById: id => panels[id] };
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../../web/workstation.js'), 'utf8'), { document });
buttons[0].click();
assert.equal(buttons[0].getAttribute('aria-expanded'), 'true');
assert.equal(panels['scene-panel'].open, true);
buttons[1].click();
assert.equal(panels['scene-panel'].open, false);
assert.equal(buttons[0].getAttribute('aria-expanded'), 'false');
assert.equal(panels['inspector-panel'].open, true);
buttons[1].click();
assert.equal(panels['inspector-panel'].open, false);
assert.equal(buttons[1].getAttribute('aria-expanded'), 'false');
console.log('Panel disclosure state passed.');
