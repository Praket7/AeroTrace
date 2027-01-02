import {test} from 'node:test';
import assert from 'node:assert/strict';

test('native preview initializes once after native click handler toggles visibility', async () => {
  let visible = false;
  let starts = 0;
  const click = () => {
    queueMicrotask(() => { if (visible) starts++; });
  };
  const nativeToggle = () => { visible = !visible; };

  click();
  nativeToggle();
  await new Promise(queueMicrotask);
  assert.equal(starts, 1);

  click();
  nativeToggle();
  await new Promise(queueMicrotask);
  assert.equal(starts, 1);

  click();
  nativeToggle();
  await new Promise(queueMicrotask);
  assert.equal(starts, 2);
});
