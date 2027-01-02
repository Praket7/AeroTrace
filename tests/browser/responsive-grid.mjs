import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const css = await readFile(new URL('../../web/studio.css', import.meta.url), 'utf8');
assert.ok(css.includes('.studio-shell{grid-template-columns:minmax(0,1fr) 318px;grid-template-rows:minmax(0,1fr) 204px;'));
assert.ok(css.includes('@media(max-width:1100px)'));
assert.ok(css.includes('@media(max-width:760px)'));
assert.ok(css.includes('@media(max-width:520px)'));
assert.ok(css.includes('@media(max-width:360px)'));
assert.ok(css.includes('@media(prefers-reduced-motion:reduce)'));
assert.match(css, /\.studio-tree:not\(\[open\]\)\{width:auto/);
assert.match(css, /\.studio-tools-popover\{/);
assert.match(css, /\.studio-policy>\.studio-bar\{cursor:pointer/);
console.log('Atelier responsive breakpoints, collapsible panels, and reduced-motion rules passed.');
