import test from 'node:test';
import assert from 'node:assert/strict';
import { Readable } from 'node:stream';
import { createHandler } from '../api/live.mjs';

const jpeg = '/9j/2Q==';
function request(method, authorization, body = '') {
  return Object.assign(Readable.from(body ? [body] : []), { method, headers: { authorization, 'content-length': String(Buffer.byteLength(body)) } });
}
function response() { return { headers: {}, setHeader(k, v) { this.headers[k] = v; }, status(code) { this.code = code; return this; }, json(data) { this.data = data; return this; } }; }
function sample() { return { image: { mime: 'image/jpeg', base64: jpeg, width_px: 1, height_px: 1, frame_id: 'topic@sample-1042', topic: '/world/default/model/x500/link/camera_link/sensor/mono_cam/image', coordinate_frame_id: 'camera_optical', source_time_ns: 1, source_clock: 'gazebo' }, telemetry: { position_m: [1, 2, 3], velocity_m_s: [0, 0, 0], frame: 'LOCAL_NED', source_time_ms: 2, source_clock: 'px4' } }; }

test('POST authorizes before body consumption and stores fixed private snapshot', async () => {
  let wrote = null;
  const handler = createHandler({ env: { AEROTRACE_INGEST_KEY: 'secret' }, now: () => 1000, storage: { put: async (...args) => { wrote = args; }, get: async () => null } });
  const denied = response(); await handler(request('POST', 'Bearer wrong', 'x'), denied); assert.equal(denied.code, 401); assert.equal(wrote, null);
  const accepted = response(); await handler(request('POST', 'Bearer secret', JSON.stringify(sample())), accepted);
  assert.equal(accepted.code, 202); assert.equal(wrote[0], 'live/latest.json'); assert.equal(wrote[2].access, 'private'); assert.equal(JSON.parse(wrote[1]).received_at, '1970-01-01T00:00:01.000Z');
});

test('GET reports stale records offline and never exposes storage errors', async () => {
  const handler = createHandler({ now: () => 20_000, storage: { get: async () => ({ stream: Readable.from([JSON.stringify({ ...sample(), received_at: new Date(0).toISOString() })]) }) } });
  const res = response(); await handler(request('GET'), res); assert.deepEqual(res.data, { status: 'offline' }); assert.equal(res.headers['Cache-Control'], 'no-store, max-age=0');
});

test('GET returns only the fresh published payload and bypasses Blob cache', async () => {
  const received = new Date(5000).toISOString();
  let options;
  const handler = createHandler({ now: () => 6000, storage: { get: async (_path, opts) => { options = opts; return { stream: Readable.from([JSON.stringify({ ...sample(), received_at: received, private_note: 'discard' })]) }; } } });
  const res = response(); await handler(request('GET'), res);
  assert.equal(options.access, 'private'); assert.equal(options.useCache, false); assert.equal(res.data.status, 'live');
  assert.equal(res.data.received_at, received); assert.equal(res.data.camera_info_status.status, 'unavailable');
  assert.deepEqual(Object.keys(res.data).sort(), ['camera_info', 'camera_info_status', 'image', 'received_at', 'status', 'telemetry']);
});

test('legacy snapshot without image topic metadata remains live and cannot expose calibration', async () => {
  const legacy = sample();
  delete legacy.image.topic;
  delete legacy.image.coordinate_frame_id;
  const payload = { ...legacy, camera_info: { topic: '/cam/info' }, camera_info_status: { status: 'live' }, received_at: new Date(5000).toISOString() };
  const handler = createHandler({ now: () => 6000, storage: { get: async () => ({ stream: Readable.from([JSON.stringify(payload)]) }) } });
  const res = response(); await handler(request('GET'), res);
  assert.equal(res.data.status, 'live');
  assert.equal(res.data.image.topic, undefined);
  assert.equal(res.data.image.coordinate_frame_id, undefined);
  assert.equal(res.data.camera_info, null);
  assert.equal(res.data.camera_info_status.status, 'unavailable');
});

test('GET preserves fresh matching intrinsics and rejects mismatched or stale calibration', async () => {
  const camera_info = { topic: '/cam/info', image_topic: sample().image.topic, published_image_topic: sample().image.topic, frame_id: 'camera_optical', published_frame_id: 'topic@sample-1042', published_coordinate_frame_id: 'camera_optical', width_px: 1, height_px: 1,
    source_width_px: 1, source_height_px: 1, k: [2, 0, 0.5, 0, 2, 0.5, 0, 0, 1], distortion: [0], arrival_utc: new Date(5000).toISOString(), provenance: 'gazebo_transport' };
  const payload = { ...sample(), camera_info, camera_info_status: { status: 'live' }, received_at: new Date(5000).toISOString() };
  const storage = { get: async () => ({ stream: Readable.from([JSON.stringify(payload)]) }) };
  const handler = createHandler({ now: () => 20000, storage });
  const fresh = response(); await handler(request('GET'), fresh); assert.equal(fresh.data.camera_info.k[0], 2);
  payload.camera_info.frame_id = 'wrong';
  const mismatch = response(); await handler(request('GET'), mismatch); assert.equal(mismatch.data.status, 'live'); assert.equal(mismatch.data.camera_info, null); assert.equal(mismatch.data.camera_info_status.status, 'unavailable');
  payload.camera_info.frame_id = 'cam'; payload.camera_info.arrival_utc = new Date(0).toISOString();
  const stale = response(); await handler(request('GET'), stale); assert.equal(stale.data.status, 'live'); assert.equal(stale.data.camera_info, null); assert.equal(stale.data.camera_info_status.status, 'unavailable');
});

test('malformed calibration degrades to unavailable while preserving live image and telemetry', async () => {
  const payload = { ...sample(), camera_info_status: { status: 'live' }, camera_info: { topic: '/cam/info', k: [1] }, received_at: new Date(5000).toISOString() };
  const handler = createHandler({ now: () => 6000, storage: { get: async () => ({ stream: Readable.from([JSON.stringify(payload)]) }) } });
  const res = response(); await handler(request('GET'), res);
  assert.equal(res.data.status, 'live'); assert.equal(res.data.image.frame_id, 'topic@sample-1042');
  assert.equal(res.data.telemetry.frame, 'LOCAL_NED'); assert.equal(res.data.camera_info, null);
  assert.equal(res.data.camera_info_status.status, 'unavailable');
});

test('rejects malformed snapshot and oversized payload', async () => {
  const handler = createHandler({ env: { AEROTRACE_INGEST_KEY: 'secret' }, storage: { put: async () => {}, get: async () => null } });
  const bad = response(); await handler(request('POST', 'Bearer secret', '{}'), bad); assert.equal(bad.code, 400);
  const partial = sample(); delete partial.image.coordinate_frame_id;
  const malformedPartial = response(); await handler(request('POST', 'Bearer secret', JSON.stringify(partial)), malformedPartial); assert.equal(malformedPartial.code, 400);
  const huge = response(); await handler(request('POST', 'Bearer secret', 'x'.repeat(1_100_000)), huge); assert.equal(huge.code, 413);
});
