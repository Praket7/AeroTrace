function node(id) { return document.getElementById(id); }
function text(id, value) { const el = node(id); if (el) el.textContent = value ?? '—'; }
const worldCalibration = node('world-calibration-status');
if (worldCalibration) worldCalibration.textContent = 'World ↔ PX4 registration: uncalibrated · explicit origins and measured registration required';
let positionView, positionEnabled = false, activeRegistration = null;

function decodeFrame(frame) {
  const channels = frame?.encoding === 'mono8' ? 1 : 3;
  if (!frame || !['mono8', 'rgb8', 'bgr8'].includes(frame.encoding) ||
      !Number.isInteger(frame.width_px) || !Number.isInteger(frame.height_px) ||
      frame.width_px < 1 || frame.height_px < 1 || frame.width_px > 8192 || frame.height_px > 8192 ||
      !Number.isInteger(frame.step_bytes) || frame.step_bytes < frame.width_px * channels ||
      frame.step_bytes > frame.width_px * channels + 1024 * 1024 ||
      frame.step_bytes * frame.height_px > 64 * 1024 * 1024 || typeof frame.data_base64 !== 'string') return null;
  const expected = frame.step_bytes * frame.height_px;
  if (frame.data_base64.length !== Math.ceil(expected / 3) * 4) return null;
  let raw;
  try { raw = atob(frame.data_base64); } catch { return null; }
  if (raw.length !== expected) return null;
  const bytes = new Uint8Array(expected);
  for (let i = 0; i < expected; i++) bytes[i] = raw.charCodeAt(i);
  const pixels = new Uint8ClampedArray(frame.width_px * frame.height_px * 4);
  for (let y = 0; y < frame.height_px; y++) for (let x = 0; x < frame.width_px; x++) {
    const src = y * frame.step_bytes + x * channels, dst = (y * frame.width_px + x) * 4;
    if (channels === 1) pixels[dst] = pixels[dst + 1] = pixels[dst + 2] = bytes[src];
    else if (frame.encoding === 'bgr8') { pixels[dst] = bytes[src + 2]; pixels[dst + 1] = bytes[src + 1]; pixels[dst + 2] = bytes[src]; }
    else { pixels[dst] = bytes[src]; pixels[dst + 1] = bytes[src + 1]; pixels[dst + 2] = bytes[src + 2]; }
    pixels[dst + 3] = 255;
  }
  return {width: frame.width_px, height: frame.height_px, pixels};
}

function drawFrame(decoded, canvas) {
  if (!canvas) return true;
  canvas.width = decoded.width; canvas.height = decoded.height;
  const ctx = canvas.getContext('2d');
  if (!ctx) return false;
  const image = ctx.createImageData(decoded.width, decoded.height);
  image.data.set(decoded.pixels);
  ctx.putImageData(image, 0, 0);
  return true;
}

export function showFrame(frame, status) {
  const canvas = node('native-camera-image'), liveCanvas = node('native-live-image');
  const message = node('native-camera-message'), liveMessage = node('native-live-message');
  const state = status?.status ?? frame?.status ?? 'waiting';
  text('native-camera-status', state); text('native-live-badge', state === 'live' ? 'LIVE' : state);
  if (!frame) {
    for (const target of [canvas, liveCanvas]) if (target) target.hidden = true;
    for (const target of [message, liveMessage]) if (target) { target.hidden = false; target.textContent = state === 'disconnected' ? 'Native transport disconnected' : state === 'stale' ? 'Camera data is stale; waiting for a new frame' : 'Waiting for native Gazebo camera frame'; }
    for (const id of ['native-camera-topic', 'native-camera-id', 'native-camera-clock', 'native-camera-arrival', 'native-camera-recorded', 'native-live-topic', 'native-live-frame', 'native-live-clock', 'native-live-arrival']) text(id, '—');
    return false;
  }
  const decoded = decodeFrame(frame);
  if (!decoded || !drawFrame(decoded, canvas) || !drawFrame(decoded, liveCanvas)) {
    for (const target of [canvas, liveCanvas]) if (target) target.hidden = true;
    for (const target of [message, liveMessage]) if (target) { target.hidden = false; target.textContent = 'Invalid native camera frame; waiting for a valid frame'; }
    text('native-camera-status', 'invalid frame'); text('native-live-badge', 'invalid frame');
    for (const id of ['native-camera-topic', 'native-camera-id', 'native-camera-clock', 'native-camera-arrival', 'native-camera-recorded', 'native-live-topic', 'native-live-frame', 'native-live-clock', 'native-live-arrival']) text(id, '—');
    return false;
  }
  if (liveCanvas) liveCanvas.hidden = false;
  if (canvas) canvas.hidden = false;
  if (message) message.hidden = true;
  if (liveMessage) liveMessage.hidden = true;
  const received = new Date().toISOString();
  const values = {'native-camera-topic': frame.topic, 'native-camera-id': frame.frame_id || '(not supplied)',
    'native-camera-clock': `${frame.source_time_ns} ns · ${frame.source_clock}`, 'native-camera-arrival': frame.arrival_utc,
    'native-camera-recorded': frame.recorder_accepted ? 'Yes' : 'No · queue drop', 'native-live-topic': frame.topic,
    'native-live-frame': frame.frame_id || '(not supplied)', 'native-live-clock': `${frame.source_time_ns} ns · ${frame.source_clock}`,
    'native-live-arrival': received};
  Object.entries(values).forEach(([id, value]) => text(id, value));
  return true;
}

export function showTelemetry(sample, status) {
  const state = status?.status ?? sample?.status?.status ?? 'waiting';
  text('telemetry-status', state); text('native-telemetry-status', state);
  if (!sample || state !== 'live') {
    positionView?.update(null, state);
    for (const id of ['native-telemetry-clock', 'native-telemetry-arrival', 'native-telemetry-recorded', 'native-telemetry-position', 'native-telemetry-velocity', 'native-position-main', 'native-velocity-main', 'native-speed-main', 'native-clock-main', 'native-arrival-main']) text(id, '—');
    text('telemetry-clock', 'Unmapped; simulation clock unavailable');
    return;
  }
  text('telemetry-clock', 'Unmapped; simulation clock unavailable');
  const position = Array.isArray(sample.position_m) && sample.position_m.length === 3 && sample.position_m.every(Number.isFinite) ? sample.position_m : null;
  if (activeRegistration?.status === 'valid' && position) positionView?.updateRegistered(position, activeRegistration);
  else positionView?.update(position, state);
  const velocity = Array.isArray(sample.velocity_m_s) && sample.velocity_m_s.length === 3 && sample.velocity_m_s.every(Number.isFinite) ? sample.velocity_m_s : null;
  const tuple = v => v ? v.map(x => x.toFixed(3)).join(', ') : '—';
  const arrival = new Date().toISOString(), speed = velocity ? Math.hypot(...velocity).toFixed(3) : '—';
  text('native-telemetry-clock', `${sample.source_time_ms} ms · ${sample.source_clock}`);
  text('native-telemetry-arrival', sample.arrival_utc);
  text('native-telemetry-recorded', sample.recorder_accepted ? 'Yes' : 'No · queue drop');
  text('native-telemetry-position', position ? `${tuple(position)} m · ${sample.frame}` : '—');
  text('native-telemetry-velocity', velocity ? `${tuple(velocity)} m/s · ${sample.frame}` : '—');
  text('native-position-main', tuple(position)); text('native-velocity-main', tuple(velocity)); text('native-speed-main', speed);
  text('native-clock-main', `${sample.source_time_ms} ms · ${sample.source_clock}`); text('native-arrival-main', arrival);
  text('telemetry-source', sample.source); text('telemetry-clock', 'Unmapped; simulation clock unavailable');
  text('st-alt', '—'); text('st-pos', '—'); text('st-speed', '—'); text('st-vel', '—'); text('st-att', '—');
  text('sim-clock', 'Unmapped native telemetry clock'); text('telemetry-position', '—'); text('telemetry-velocity', '—'); text('telemetry-attitude', '—');
  const list = node('native-live-rows');
  if (list) {
    const row = document.createElement('div'); row.className = 'native-live-row';
    row.textContent = `${arrival} · position [m] ${tuple(position)} · velocity [m/s] ${tuple(velocity)} · speed [m/s] ${speed}`;
    list.prepend(row); while (list.children.length > 120) list.lastElementChild.remove();
  }
}

export function cameraInfoState(info, frame, status = {status: 'unavailable'}) {
  if (!info || !frame || status.status !== 'live') return {status: 'unavailable', reason: status.status || 'no matching camera info'};
  if (typeof info.topic !== 'string' || !info.topic.startsWith('/') || info.image_topic !== frame.topic ||
      info.frame_id !== frame.coordinate_frame_id ||
      info.width_px !== frame.width_px || info.height_px !== frame.height_px ||
      !Array.isArray(info.k) || info.k.length !== 9 || !info.k.every(Number.isFinite) ||
      info.k[0] <= 0 || info.k[4] <= 0 || !Array.isArray(info.distortion) ||
      !info.distortion.every(Number.isFinite)) return {status: 'unavailable', reason: 'topic, frame, or image size mismatch'};
  return {status: 'available', info};
}

function showCameraInfo(info, frame, status) {
  const state = cameraInfoState(info, frame, status);
  const label = node('camera-calibration-status');
  const values = node('camera-calibration-values');
  if (!label || !values) return;
  if (state.status !== 'available') {
    label.textContent = `Camera intrinsics: unavailable · ${state.reason}`;
    values.textContent = 'Waiting for camera info that matches the configured image topic, frame ID and dimensions.';
    return;
  }
  const camera = state.info;
  label.textContent = 'Camera intrinsics: live Gazebo camera_info · matched';
  values.textContent = `Camera info topic ${camera.topic} · image topic ${camera.image_topic} · frame ${camera.frame_id} · ${camera.width_px} × ${camera.height_px} px · fx ${camera.k[0]} px · fy ${camera.k[4]} px · cx ${camera.k[2]} px · cy ${camera.k[5]} px · distortion [${camera.distortion.join(', ')}] · received ${camera.arrival_utc} · Gazebo transport`;
}

function showRegistration(registration) {
  const label = node('world-calibration-status');
  if (!registration || registration.status !== 'valid') {
    activeRegistration = null;
    const frame = node('native-position-frame-label');
    if (frame) frame.textContent = 'PX4 local frame · unregistered';
    if (label) label.textContent = `World ↔ PX4 registration: unavailable · ${registration?.reason || 'no validated registration supplied'}`;
    return;
  }
  const transform = registration.transform;
  if (!transform || transform.source_frame !== 'world_enu' || transform.target_frame !== 'local_ned' ||
      typeof transform.world_origin_id !== 'string' || typeof transform.px4_origin_id !== 'string' ||
      !Array.isArray(transform.rotation_ned_from_enu) || transform.rotation_ned_from_enu.length !== 3 ||
      !transform.rotation_ned_from_enu.flat().every(Number.isFinite) ||
      !Array.isArray(transform.translation_ned_m) || transform.translation_ned_m.length !== 3 ||
      !transform.translation_ned_m.every(Number.isFinite)) {
    activeRegistration = null;
    if (label) label.textContent = 'World ↔ PX4 registration: unavailable · invalid transform';
    return;
  }
  activeRegistration = registration;
  const frame = node('native-position-frame-label');
  if (frame) frame.textContent = `Registered world ENU · origin ${transform.world_origin_id}`;
  if (label) label.textContent = `World ↔ PX4 registration: valid · ${transform.world_origin_id} → ${transform.px4_origin_id} · valid from ${registration.valid_from_utc}${registration.valid_until_utc ? ` until ${registration.valid_until_utc}` : ''}`;
}

function setLiveMode() {
  document.body.classList.add('native-live-mode');
  const heading = node('studio-view-label');
  if (heading) heading.textContent = 'Live simulation';
  for (const id of ['native-live-stage', 'native-live-inspector', 'native-live-timeline']) { const el = node(id); if (el) el.hidden = false; }
  const previewToggle = node('native-preview-toggle');
  previewToggle?.addEventListener('click', () => {
    const show = previewToggle.getAttribute('aria-pressed') !== 'true';
    previewToggle.setAttribute('aria-pressed', String(show)); previewToggle.textContent = show ? 'Hide synthetic preview' : 'Show synthetic preview';
    document.body.classList.toggle('native-show-preview', show);
    positionView?.setActive(positionEnabled && !show);
  });
  const positionToggle = node('native-position-toggle'), positionWrap = node('native-position-wrap');
  positionToggle?.addEventListener('click', async () => {
    positionEnabled = !positionEnabled;
    positionToggle.setAttribute('aria-pressed', String(positionEnabled));
    positionToggle.textContent = positionEnabled ? 'Show live Gazebo camera' : 'Show 3D local position';
    if (positionEnabled) {
      if (!positionView) { const module = await import('./native-position.mjs'); positionView = module.createPositionView(node('native-position-canvas'), positionWrap); }
      positionWrap.hidden = false; const image = node('native-live-image'); if (image) image.hidden = true;
      const message = node('native-live-message'); if (message) message.hidden = true;
      positionView.setActive(!document.body.classList.contains('native-show-preview'));
    } else {
      positionView?.setActive(false); positionWrap.hidden = true;
      const state = node('native-telemetry-status')?.textContent;
      if (state === 'live') { const image = node('native-live-image'); if (image) image.hidden = false; }
      else { const message = node('native-live-message'); if (message) message.hidden = false; }
    }
  });
  text('studio-timeline-source', 'Live samples · browser receive time');
  for (const id of ['studio-play', 'studio-scrub']) { const el = node(id); if (el) el.disabled = true; }
  document.querySelectorAll('[data-transport]').forEach(el => el.disabled = true);
}

function markUnverifiedInputs() {
  const canvas = node('camera-image'); if (canvas) canvas.hidden = true;
  text('camera-status', 'Unavailable'); text('camera-message', 'No mapped, calibrated policy delivery recorded');
  const inspect = node('frame-inspect'); if (inspect) inspect.disabled = true;
  for (const id of ['telemetry-source', 'telemetry-clock', 'telemetry-position', 'telemetry-velocity', 'telemetry-attitude']) text(id, '—');
  text('sim-clock', '—');
}

let cameraGeneration, latestCamera, active = false;
async function refresh() {
  if (active) return;
  active = true; markUnverifiedInputs();
  try {
    const query = cameraGeneration === undefined ? '' : `?after_camera_generation=${cameraGeneration}`;
    const response = await fetch(`/api/native${query}`, {cache: 'no-store'});
    if (!response.ok) throw new Error('native endpoint unavailable');
    const data = await response.json();
    if (!Number.isInteger(data.camera_generation) || data.camera_generation < 0 || !data.camera_status || !data.telemetry_status) throw new Error('invalid native snapshot');
    const changed = cameraGeneration !== data.camera_generation;
    cameraGeneration = data.camera_generation;
    if (Object.hasOwn(data, 'camera')) {
      if (data.camera) latestCamera = data.camera;
      if (data.camera) showFrame(data.camera, data.camera_status);
      else if (data.camera_status.status !== 'live') { latestCamera = null; showFrame(null, data.camera_status); }
    } else if (data.camera_status.status !== 'live') { latestCamera = null; showFrame(null, data.camera_status); }
    else if (changed) { latestCamera = null; showFrame(null, {status: 'waiting'}); }
    showCameraInfo(data.camera_info, latestCamera,
      data.camera_status.status === 'live' ? data.camera_info_status : data.camera_status);
    showRegistration(data.coordinate_calibration);
    if (data.camera_status.status !== 'live') { text('native-live-badge', data.camera_status.status); if (data.camera_status.status !== 'live') { const c = node('native-live-image'); if (c) c.hidden = true; const m = node('native-live-message'); if (m) { m.hidden = false; m.textContent = data.camera_status.status === 'stale' ? 'Camera data is stale; waiting for a new frame' : data.camera_status.status === 'disconnected' ? 'Native transport disconnected' : 'Waiting for native Gazebo camera frame'; } } }
    showTelemetry(data.telemetry, data.telemetry_status);
    if (positionEnabled) { const image = node('native-live-image'); if (image) image.hidden = true; const message = node('native-live-message'); if (message) message.hidden = true; }
    if (data.camera_status.status !== 'live') text('native-live-badge', data.camera_status.status);
  } catch {
    showFrame(null, {status: 'disconnected'}); showTelemetry(null, {status: 'disconnected'});
  } finally { active = false; }
}

const nativeEnabled = typeof document !== 'undefined' && (
  new URL(document.location.href).searchParams.get('native') === 'enabled' ||
  new URL(import.meta.url).searchParams.get('native') === 'enabled'
);
if (nativeEnabled) {
  setLiveMode(); refresh(); setInterval(refresh, 500);
}
