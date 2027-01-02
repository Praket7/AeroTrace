import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {DEFAULT_IMPORT_BYTES, drawRgb8, validateReplayFiles} from '../../web/native-replay.mjs';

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

test('enforces user budget boundary and reports sequential verification progress', async () => {
  const content = bytes([1,2,3,4,5,6,7,8]);
  const [inv,index,frame] = bundle(content);
  const total = inv.size + index.size + frame.size;
  const progress = [];
  await assert.rejects(validateReplayFiles([inv,index,frame], {maxBytes:total - 1}), /selected import budget/);
  const frames = await validateReplayFiles([inv,index,frame], {maxBytes:total, onProgress: item => progress.push(item)});
  assert.equal(frames.length, 1);
  assert.equal(progress.length, 2);
  assert.equal(progress.at(-1).verifiedBytes, total);
  assert.equal(DEFAULT_IMPORT_BYTES, 1024 * 1024 * 1024);
});

test('honors cancellation before import and during artifact verification', async () => {
  const content = bytes([1,2,3]);
  const [inv,index,frame] = bundle(content);
  const before = new AbortController(); before.abort();
  await assert.rejects(validateReplayFiles([inv,index,frame], {signal:before.signal}), /Import cancelled/);
  const during = new AbortController();
  await assert.rejects(validateReplayFiles([inv,index,frame], {signal:during.signal, onProgress:() => during.abort()}), /Import cancelled/);
});

test('rejects an artifact that exceeds the per-file ceiling before reading it', async () => {
  const oversized = {name:'large.bin',size:256*1024*1024+1,webkitRelativePath:'bundle/large.bin',async text(){throw new Error('must not read');},async arrayBuffer(){throw new Error('must not read');}};
  await assert.rejects(validateReplayFiles([oversized]), /256 MiB per-file limit/);
});

test('accepts real native index entries without stride and aligns millisecond telemetry to nanosecond frame time', async () => {
  const content = bytes([10,20,30,40,50,60]);
  const shaValue = sha(content);
  const index = Buffer.from(JSON.stringify([{path:'camera/frame.bin',clock:'gazebo_sim_time_ns',source_time_ns:12000000,encoding:'rgb8',width_px:2,height_px:1,frame_id:'camera',sha256:shaValue}]));
  const telemetry = Buffer.from(JSON.stringify({simulation_time_mapping:{status:'identity',clock:'gazebo_sim_time_ns'},source_time_ms:11,position_m:[1,2,3],velocity_m_s:[0,0,0]})+'\n');
  const mapping = Buffer.from(JSON.stringify({status:'verified_conditional',source_clock:'px4_boot_ms',target_clock:'gazebo_sim_time_ns',source_unit:'ns',target_unit:'ns',model:'affine',slope:1,offset_ns:7_000_000,drift_ppm:0,uncertainty_bound_ns:2001,valid_source_interval_ns:[1_000_000,5_000_000],pair_count:5,max_residual_ns:1,pairing_method:'synthetic',anchors:[]}));
  const inventory = Buffer.from(JSON.stringify({schema_version:1,artifacts:[['camera-index.json',index],['camera/frame.bin',content],['native-telemetry.jsonl',telemetry],['clock-mapping.json',mapping]].map(([path,data])=>({path,sha256:sha(data)}))}));
  const files = [
    {...file('bundle.json',inventory),webkitRelativePath:'bundle/bundle.json'},
    {...file('camera-index.json',index),webkitRelativePath:'bundle/camera-index.json'},
    {...file('frame.bin',content),webkitRelativePath:'bundle/camera/frame.bin'},
    {...file('native-telemetry.jsonl',telemetry),webkitRelativePath:'bundle/native-telemetry.jsonl'},
    {...file('clock-mapping.json',mapping),webkitRelativePath:'bundle/clock-mapping.json'}
  ];
  const frames = await validateReplayFiles(files);
  assert.equal(frames[0].step_bytes, 6);
  assert.equal(frames.nativeTelemetry[0].source_time_ms, 11);
  assert.equal(frames.clockMapping.offset_ns, 7_000_000);
});
