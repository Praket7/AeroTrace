import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const css = await readFile(new URL('../../web/studio.css', import.meta.url), 'utf8');
const desktop = css.match(/\.studio-shell\{([^}]+)\}/)?.[1] ?? '';
const tree = css.match(/\.studio-tree-content\{([^}]+)\}/)?.[1] ?? '';
const inspector = css.match(/\.studio-inspector\{([^}]+)\}/)?.[1] ?? '';

assert.match(desktop, /grid-template-rows:minmax\(0,1fr\) 245px/);
assert.match(desktop, /height:calc\(100dvh - 50px\)/);
assert.match(desktop, /min-height:0/);
assert.match(tree, /flex:1/);
assert.match(tree, /min-height:0/);
assert.match(tree, /overflow:auto/);
assert.match(inspector, /overflow:auto/);
assert.ok(css.includes('@media(max-width:900px)'));
assert.ok(css.includes('.studio-shell{height:auto;min-height:0;grid-template-columns:1fr;grid-template-rows:auto;'));
console.log('Responsive grid constraints and independently scrollable desktop side panels passed.');
