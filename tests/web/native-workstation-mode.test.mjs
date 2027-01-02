import assert from 'node:assert/strict';
import {test} from 'node:test';
import {readFile} from 'node:fs/promises';

async function loadMode(url, response) {
  const calls = {fetch: 0, intervals: [], intervalFn: null, queries: []}, nodes = new Map();
  const makeCanvas = () => { const canvas = {textContent:'', hidden:true, style:{}, draws:0}; canvas.getContext=()=>({createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),putImageData(){canvas.draws++;}}); return canvas; };
  globalThis.document = {location: {href: new URL(url, import.meta.url).href}, baseURI: new URL(url, import.meta.url).href, body: {classList: {add() {}, toggle() {}}}, createElement: () => ({className:'', textContent:'', remove(){}}), querySelectorAll: () => [], getElementById: id => {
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

test('native activation follows the module entrypoint query when the page URL is static', async () => {
  const {calls, nodes} = await loadMode('../../web/native-workstation.mjs?native=enabled&case=server-entry', new Error('offline'));
  assert.equal(calls.fetch, 1);
  assert.deepEqual(calls.intervals, [500]);
  assert.equal(nodes.get('native-camera-status').textContent, 'disconnected');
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

test('camera intrinsics require fresh matching topic, frame, and dimensions', async () => {
  await loadMode('../../web/native-workstation.mjs?case=intrinsics');
  const module = await import('../../web/native-workstation.mjs?case=intrinsics-api');
  const info = {topic:'/camera/info', image_topic:'/camera/image', frame_id:'optical', width_px:1280, height_px:960,
    k:[539.93633,0,640,0,539.93637,480,0,0,1], distortion:[0,0,0,0,0]};
  const frame = {topic:'/camera/image', coordinate_frame_id:'optical', width_px:1280, height_px:960};
  assert.equal(module.cameraInfoState(info, frame, {status:'live'}).status, 'available');
  assert.equal(module.cameraInfoState(info, frame, {status:'stale'}).status, 'unavailable');
  assert.equal(module.cameraInfoState({...info, frame_id:'wrong'}, frame, {status:'live'}).status, 'unavailable');
  assert.equal(module.cameraInfoState({...info, width_px:640}, frame, {status:'live'}).status, 'unavailable');
  assert.equal(module.cameraInfoState({...info, image_topic:'/other'}, frame, {status:'live'}).status, 'unavailable');
});

test('main workstation has one viewport and advanced tools preserve existing controls', async () => {
  const main = await readFile(new URL('../../web/index.html', import.meta.url), 'utf8');
  const tools = await readFile(new URL('../../web/tools.html', import.meta.url), 'utf8');
  assert.equal((main.match(/class="studio-stage"/g) || []).length, 1);
  assert.doesNotMatch(main, /Open detailed tools and evidence|class="studio-legacy"/);
  assert.match(main, /href="\.\/tools\.html"/);
  for (const id of ['scene-objects', 'native-camera-image', 'playback-seek', 'comparison-mode', 'investigation-bookmark-add', 'ulog-file']) {
    assert.ok(tools.includes(`id="${id}"`), `advanced tools retain ${id}`);
  }
  assert.match(tools, /World ↔ PX4 registration: uncalibrated/);
  assert.match(tools, /Back to simulation/);
  assert.match(main, /href="\.\/tools\.html#native-replay-import"/);
  assert.match(tools, /id="native-replay-entry"/);
  assert.match(tools, /camera-calibration-values/);
});

test('native workstation defers synthetic preview imports until the preview toggle', async () => {
  const studio = await readFile(new URL('../../web/studio.mjs', import.meta.url), 'utf8');
  assert.match(studio, /native-workstation\.mjs/);
  assert.match(studio, /searchParams\.get\('native'\) === 'enabled'/);
  assert.match(studio, /import\('three'\)/);
  assert.match(studio, /if \(nativeEntry\)[\s\S]*native-preview-toggle[\s\S]*startPreview\(\)/);
  assert.match(studio, /else \{\s*startPreview\(\);/);
  assert.doesNotMatch(studio.slice(0, studio.indexOf('async function startPreview')), /from ['"](?:three|\.\/reference-courtyard)/);
});

test('live and calibration labels stay clear and technical samples are optional details', async () => {
  const html = await readFile(new URL('../../web/index.html', import.meta.url), 'utf8');
  const tools = await readFile(new URL('../../web/tools.html', import.meta.url), 'utf8');
  const css = await readFile(new URL('../../web/studio.css', import.meta.url), 'utf8');
  assert.match(html, /id="studio-view-label">Industrial inspection preview/);
  assert.match(html, /<strong>Drone camera<\/strong>/);
  assert.match(html, /<details class="native-live-details"><summary>Camera technical details/);
  assert.match(html, /Position · north \/ east \/ down \[m\] · local frame/);
  assert.match(html, /Velocity · north \/ east \/ down \[m\/s\] · local frame/);
  assert.match(html, /<details id="native-live-timeline"/);
  assert.match(tools, /Calibration settings/);
  assert.match(css, /studio-topnav a:focus-visible/);
});
