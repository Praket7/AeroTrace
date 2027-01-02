import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {drawRgb8, validateReplayFiles} from '../../web/native-replay.mjs';

const bytes = value => Buffer.from(value);
function file(name, data) {
  const body = bytes(data);
  return {name, size: body.length, async text() { return body.toString('utf8'); }, async arrayBuffer() { return body.buffer.slice(body.byteOffset, body.byteOffset + body.byteLength); }};
}
const sha = data => createHash('sha256').update(data).digest('hex');
function bundle(frameBytes, changes = {}) {
  const index = Buffer.from(JSON.stringify([{path:'camera/frame.bin',clock:'gazebo_sim_time_ns',source_time_ns:5,encoding:'rgb8',width_px:1,height_px:2,step_bytes:4,frame_id:'camera',sha256:sha(frameBytes)}]));
  const artifacts = [['camera-index.json', index], ['camera/frame.bin', frameBytes]];
  const inventory = Buffer.from(JSON.stringify({schema_version:1,artifacts:artifacts.map(([path,data])=>({path,sha256:sha(data)}))}));
  return [{...file('bundle.json', inventory),webkitRelativePath:'bundle/bundle.json'},
    {...file('camera-index.json', changes.index ?? index),webkitRelativePath:'bundle/camera-index.json'},
    {...file('frame.bin',frameBytes),webkitRelativePath:'bundle/camera/frame.bin'}];
}

test('accepts padded RGB8 native frames with verified inventory and rejects corrupt or unsupported data', async () => {
  const content = bytes([255,0,0,99,0,255,0,99]);
  const [inv,index,frame] = bundle(content);
  const frames = await validateReplayFiles([inv,index,frame]);
  assert.equal(frames[0].step_bytes,4);
  assert.equal(frames[0].width_px,1);
  assert.equal(frames[0].height_px,2);
  assert.equal(frames[0].file.size,8);
  let rendered;
  const canvas = {getContext() { return {createImageData(width,height) { return {data:new Uint8ClampedArray(width*height*4)}; }, putImageData(image) { rendered = [...image.data]; }}; }};
  drawRgb8(canvas,{...frames[0],file:content});
  assert.deepEqual(rendered,[255,0,0,255,0,255,0,255]);
  const brokenFrame = {...file('frame.bin',bytes([1,2,3])),webkitRelativePath:'bundle/camera/frame.bin'};
  await assert.rejects(validateReplayFiles([inv,index,brokenFrame]), /Hash mismatch/);
  const unsupportedIndex = Buffer.from(JSON.stringify([{path:'camera/frame.bin',clock:'gazebo_sim_time_ns',source_time_ns:5,encoding:'rgba8',width_px:1,height_px:2,step_bytes:4,frame_id:'camera'}]));
  const unsupportedInventory = Buffer.from(JSON.stringify({schema_version:1,artifacts:[{path:'camera-index.json',sha256:sha(unsupportedIndex)},{path:'camera/frame.bin',sha256:sha(content)}]}));
  await assert.rejects(validateReplayFiles([{...file('bundle.json',unsupportedInventory),webkitRelativePath:'bundle/bundle.json'}, {...file('camera-index.json',unsupportedIndex),webkitRelativePath:'bundle/camera-index.json'},frame]), /Unsupported or invalid RGB8/);
});
