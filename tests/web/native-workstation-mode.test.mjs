import assert from 'node:assert/strict';
import {test} from 'node:test';

async function loadMode(url, response) {
  const calls = {fetch: 0, intervals: [], intervalFn: null, queries: []}, nodes = new Map();
  const makeCanvas = () => { const canvas = {textContent:'', hidden:true, style:{}, draws:0}; canvas.getContext=()=>({createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),putImageData(){canvas.draws++;}}); return canvas; };
  globalThis.document = {body: {classList: {add() {}, toggle() {}}}, createElement: () => ({className:'', textContent:'', remove(){}}), querySelectorAll: () => [], getElementById: id => {
    if (!nodes.has(id)) nodes.set(id, id.endsWith('-image') ? makeCanvas() : {textContent: '', hidden: false, children: [], prepend() {}, addEventListener() {}, setAttribute() {}, getAttribute() { return 'false'; }});
    return nodes.get(id);
  }};
  globalThis.window = {};
  globalThis.fetch = async path => { calls.fetch++; calls.queries.push(path); if (response instanceof Error) throw response; return response ?? {ok: false}; };
  globalThis.setInterval = (fn, ms) => { calls.intervalFn = fn; calls.intervals.push(ms); };
  await import(url); await new Promise(resolve => setImmediate(resolve));
  return {calls, nodes};
}

test('static mode never polls absent native endpoint', async () => {
  const {calls, nodes} = await loadMode('../../web/native-workstation.mjs?case=static');
  assert.equal(calls.fetch, 0); assert.deepEqual(calls.intervals, []); assert.equal(nodes.has('native-camera-status'), false);
});

test('explicit native mode reports disconnected and clears main live values on network failure', async () => {
  const {calls, nodes} = await loadMode('../../web/native-workstation.mjs?native=enabled&case=offline', new Error('offline'));
  assert.equal(calls.fetch, 1); assert.deepEqual(calls.intervals, [500]);
  assert.equal(nodes.get('native-camera-status').textContent, 'disconnected');
  assert.equal(nodes.get('native-telemetry-status').textContent, 'disconnected');
  assert.equal(nodes.get('native-position-main').textContent, '—');
  assert.equal(nodes.get('native-live-stage').hidden, false);
});

test('live snapshot drives only native camera and NED values; unchanged camera generation is retained', async () => {
  const frame = {width_px: 1, height_px: 1, step_bytes: 3, encoding: 'rgb8', data_base64: Buffer.from([1,2,3]).toString('base64'), topic: '/gazebo/cam', frame_id: 'f1', source_time_ns: 4, source_clock: 'gazebo_header_unverified', arrival_utc: '2027-01-01T00:00:00Z', recorder_accepted: true};
  const snapshot = {camera_generation: 1, camera_status: {status: 'live'}, camera: frame, telemetry_status: {status: 'live'}, telemetry: {status: {status:'live'}, source: 'MAVLink 1/1', source_time_ms: 12, source_clock: 'px4_boot_ms', arrival_utc: '2027-01-01T00:00:01Z', frame: 'local_ned_m', position_m: [1,2,3], velocity_m_s: [3,4,0]}};
  const {calls, nodes} = await loadMode('../../web/native-workstation.mjs?native=enabled&case=live', {ok: true, json: async () => snapshot});
  assert.equal(nodes.get('native-live-badge').textContent, 'LIVE'); assert.equal(nodes.get('native-live-frame').textContent, 'f1');
  assert.equal(nodes.get('native-position-main').textContent, '1.000, 2.000, 3.000');
  assert.equal(nodes.get('native-speed-main').textContent, '5.000');
  assert.equal(nodes.get('st-att').textContent, '—');
  snapshot.camera_generation = 1; delete snapshot.camera;
  await calls.intervalFn();
  assert.deepEqual(calls.queries, ['/api/native', '/api/native?after_camera_generation=1']);
  assert.equal(nodes.get('native-live-frame').textContent, 'f1');
});

test('invalid snapshot and stale/disconnected states never retain live telemetry values', async () => {
  const {calls, nodes} = await loadMode('../../web/native-workstation.mjs?native=enabled&case=invalid', {ok: true, json: async () => ({camera_generation: 'bad'})});
  assert.equal(nodes.get('native-camera-status').textContent, 'disconnected');
  assert.equal(nodes.get('native-speed-main').textContent, '—');
  const module = await import('../../web/native-workstation.mjs?case=render');
  module.showTelemetry({position_m:[9,9,9],velocity_m_s:[9,9,9]}, {status:'stale'});
  assert.equal(nodes.get('native-position-main').textContent, '—');
});

test('invalid camera frame clears previous live image and badge', async () => {
  const frame = {width_px:1,height_px:1,step_bytes:3,encoding:'rgb8',data_base64:'AQID',topic:'/cam',source_time_ns:1,source_clock:'test'};
  const snapshot = {camera_generation:1,camera_status:{status:'live'},camera:frame,telemetry_status:{status:'waiting'}};
  const {nodes} = await loadMode('../../web/native-workstation.mjs?native=enabled&case=invalid-frame', {ok:true,json:async()=>snapshot});
  assert.equal(nodes.get('native-live-image').hidden,false);
  frame.data_base64='not base64'; snapshot.camera_generation=2;
  const module = await import('../../web/native-workstation.mjs?case=invalid-frame-render');
  assert.equal(module.showFrame(frame,{status:'live'}),false);
  assert.equal(nodes.get('native-live-badge').textContent,'invalid frame');
  assert.equal(nodes.get('native-live-image').hidden,true);
  assert.match(nodes.get('native-live-message').textContent,/Invalid native camera frame/);
});
