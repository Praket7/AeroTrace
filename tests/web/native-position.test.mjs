import assert from 'node:assert/strict';
import {test} from 'node:test';
import {appendTrail, nedToThree, registeredWorldPosition} from '../../web/native-position.mjs';

test('local NED maps east, north, and negative down into Three coordinates', () => {
  assert.deepEqual(nedToThree([2, 5, 3]), [5, 2, -3]);
  assert.equal(nedToThree([1, NaN, 2]), null);
});

test('trail retains recent valid points within its bound', () => {
  let trail = [];
  for (let n = 0; n < 4; n++) trail = appendTrail(trail, [n, n + 10, -n], 3);
  assert.deepEqual(trail, [[11, 1, 1], [12, 2, 2], [13, 3, 3]]);
  assert.equal(appendTrail(trail, [Infinity, 0, 0], 3), trail);
});

test('registered NED position maps back to world ENU only with a valid named transform', () => {
  const registration = {status:'valid', transform:{source_frame:'world_enu', target_frame:'local_ned',
    world_origin_id:'world-a', px4_origin_id:'ekf-a',
    rotation_ned_from_enu:[[0,1,0],[1,0,0],[0,0,-1]], translation_ned_m:[10,20,3]}};
  assert.deepEqual(registeredWorldPosition([12,21,0], registration), [1,2,3]);
  assert.equal(registeredWorldPosition([12,21,0], {...registration, status:'unavailable'}), null);
  assert.equal(registeredWorldPosition([12,21,0], {...registration, transform:{...registration.transform, world_origin_id:''}}), null);
});
