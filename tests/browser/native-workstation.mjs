import assert from 'node:assert/strict';

const {showFrame, showTelemetry} = await import('../../web/native-workstation.mjs');
const nodes = new Map();
const canvas = {hidden: true, style: {}, getContext: () => ({
  createImageData: (width, height) => ({width, height, data: new Uint8ClampedArray(width * height * 4)}),
  putImageData: image => { canvas.image = [...image.data]; },
})};
for (const id of ['native-camera-image', 'native-camera-message', 'native-camera-status',
  'native-camera-topic', 'native-camera-id', 'native-camera-clock', 'native-camera-arrival',
  'native-telemetry-clock', 'native-telemetry-arrival', 'native-telemetry-position',
  'native-telemetry-velocity', 'telemetry-status', 'telemetry-source', 'telemetry-clock',
  'telemetry-position', 'telemetry-velocity', 'telemetry-attitude', 'sim-clock']) {
  nodes.set(id, id === 'native-camera-image' ? canvas : {textContent: '', hidden: false});
}
globalThis.document = {getElementById: id => nodes.get(id)};

showFrame({width_px: 1, height_px: 1, step_bytes: 3, encoding: 'bgr8',
  data_base64: Buffer.from([3, 2, 1]).toString('base64'), topic: '/camera', frame_id: 'frame-1',
  source_time_ns: 21, source_clock: 'gazebo_header_unverified', arrival_utc: '2027-01-01T00:00:00Z'}, {status: 'live'});
assert.deepEqual(canvas.image, [1, 2, 3, 255]);
assert.equal(nodes.get('native-camera-clock').textContent, '21 ns · gazebo_header_unverified');
showTelemetry({source: 'MAVLink 1/1', source_time_ms: 8, source_clock: 'px4_boot_ms',
  arrival_utc: '2027-01-01T00:00:01Z', position_m: [1, 2, 3], velocity_m_s: [4, 5, 6], frame: 'local_ned_m'}, {status: 'stale'});
assert.equal(nodes.get('telemetry-clock').textContent, 'Unmapped; simulation clock unavailable');
assert.equal(nodes.get('native-telemetry-velocity').textContent, '—');
assert.equal(nodes.get('telemetry-status').textContent, 'stale');
console.log('Native workstation frame conversion, source clocks and unmapped telemetry passed.');
