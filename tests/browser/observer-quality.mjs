import assert from 'node:assert/strict';
import { observerPixelRatio } from '../../web/observer-quality.mjs';
assert.equal(observerPixelRatio('low', 2), 1);
assert.equal(observerPixelRatio('standard', 3), 2);
assert.equal(observerPixelRatio('standard', 1.5), 1.5);
assert.equal(observerPixelRatio('low', 0.75), 0.75);
assert.equal(observerPixelRatio('low', NaN), 1);
assert.throws(() => observerPixelRatio('other', 2));
console.log('Observer quality pixel-ratio checks passed.');
