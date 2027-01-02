function text(id, value) {
  const node = document.getElementById(id);
  if (node) node.textContent = value ?? '—';
}

export function showFrame(frame, status) {
  const canvas = document.getElementById('native-camera-image');
  const message = document.getElementById('native-camera-message');
  text('native-camera-status', status?.status ?? 'waiting');
  if (!frame) {
    canvas.hidden = true;
    message.hidden = false;
    message.textContent = status?.status === 'disconnected' ? 'Native transport disconnected' : 'Waiting for native frame';
    for (const id of ['native-camera-topic', 'native-camera-id', 'native-camera-clock', 'native-camera-arrival', 'native-camera-recorded']) text(id, '—');
    return;
  }
  const channels = frame.encoding === 'mono8' ? 1 : 3;
  if (!['mono8', 'rgb8', 'bgr8'].includes(frame.encoding) ||
      !Number.isInteger(frame.width_px) || !Number.isInteger(frame.height_px) ||
      frame.width_px < 1 || frame.height_px < 1 ||
      !Number.isInteger(frame.step_bytes) || frame.step_bytes < frame.width_px * channels) return;
  const bytes = Uint8Array.from(atob(frame.data_base64), char => char.charCodeAt(0));
  if (bytes.length !== frame.step_bytes * frame.height_px || bytes.length > 64 * 1024 * 1024) return;
  canvas.width = frame.width_px;
  canvas.height = frame.height_px;
  canvas.style.aspectRatio = `${frame.width_px} / ${frame.height_px}`;
  const ctx = canvas.getContext('2d');
  const image = ctx.createImageData(frame.width_px, frame.height_px);
  for (let y = 0; y < frame.height_px; y++) for (let x = 0; x < frame.width_px; x++) {
    const source = y * frame.step_bytes + x * channels;
    const target = (y * frame.width_px + x) * 4;
    if (channels === 1) image.data.set([bytes[source], bytes[source], bytes[source], 255], target);
    else image.data.set(frame.encoding === 'bgr8'
      ? [bytes[source + 2], bytes[source + 1], bytes[source], 255]
      : [bytes[source], bytes[source + 1], bytes[source + 2], 255], target);
  }
  ctx.putImageData(image, 0, 0);
  canvas.hidden = false;
  message.hidden = true;
  text('native-camera-topic', frame.topic);
  text('native-camera-id', frame.frame_id || '(not supplied)');
  text('native-camera-clock', `${frame.source_time_ns} ns · ${frame.source_clock}`);
  text('native-camera-arrival', frame.arrival_utc);
  text('native-camera-recorded', frame.recorder_accepted ? 'Yes' : 'No · queue drop');
}

export function showTelemetry(sample, status) {
  text('telemetry-status', status?.status ?? 'waiting');
  if (!sample) {
    for (const id of ['native-telemetry-clock', 'native-telemetry-arrival', 'native-telemetry-recorded', 'native-telemetry-position', 'native-telemetry-velocity']) text(id, '—');
    return;
  }
  text('native-telemetry-clock', `${sample.source_time_ms} ms · ${sample.source_clock}`);
  text('native-telemetry-arrival', sample.arrival_utc);
  text('native-telemetry-recorded', sample.recorder_accepted ? 'Yes' : 'No · queue drop');
  text('native-telemetry-position', `${sample.position_m.map(x => x.toFixed(3)).join(', ')} m · ${sample.frame}`);
  text('native-telemetry-velocity', `${sample.velocity_m_s.map(x => x.toFixed(3)).join(', ')} m/s · ${sample.frame}`);
  text('telemetry-source', sample.source);
  text('telemetry-clock', 'Unmapped; simulation clock unavailable');
  text('sim-clock', 'Unmapped native telemetry clock');
  text('telemetry-position', '—');
  text('telemetry-velocity', '—');
  text('telemetry-attitude', '—');
}

function markUnverifiedInputs() {
  const canvas = document.getElementById('camera-image');
  if (canvas) canvas.hidden = true;
  text('camera-status', 'Unavailable');
  text('camera-message', 'No mapped, calibrated policy delivery recorded');
  const inspect = document.getElementById('frame-inspect');
  if (inspect) inspect.disabled = true;
  for (const id of ['telemetry-source', 'telemetry-clock', 'telemetry-position', 'telemetry-velocity', 'telemetry-attitude']) text(id, '—');
  text('sim-clock', '—');
}

let cameraGeneration;
async function refresh() {
  markUnverifiedInputs();
  try {
    const query = cameraGeneration === undefined ? '' : `?after_camera_generation=${cameraGeneration}`;
    const response = await fetch(`/api/native${query}`, {cache: 'no-store'});
    if (!response.ok) throw new Error('native endpoint unavailable');
    const data = await response.json();
    cameraGeneration = data.camera_generation;
    if (Object.hasOwn(data, 'camera')) showFrame(data.camera, data.camera_status);
    else text('native-camera-status', data.camera_status?.status ?? 'waiting');
    showTelemetry(data.telemetry, data.telemetry_status);
  } catch {
    if (window.aerotraceNativeReplayActive) return;
    showFrame(null, {status: 'disconnected'});
    showTelemetry(null, {status: 'disconnected'});
  }
}

// Public static deployments have no native endpoint. Only the loopback
// NativeWorkstation server opts into polling through its served module URL.
if (typeof document !== 'undefined' && new URL(import.meta.url).searchParams.get('native') === 'enabled') {
  refresh();
  setInterval(refresh, 500);
}
