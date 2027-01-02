const MAX_BYTES = 64 * 1024 * 1024;
const MAX_PIXELS = 16 * 1024 * 1024;
const safePath = path => typeof path === 'string' && path.length > 0 &&
  !path.startsWith('/') && !path.includes('\\') && path.split('/').every(part => part && part !== '.' && part !== '..');

export async function validateReplayFiles(files) {
  const entries = [...files];
  const byPath = new Map();
  let total = 0;
  for (const file of entries) {
    const path = file.webkitRelativePath?.split('/').slice(1).join('/') || file.name;
    if (!safePath(path) || byPath.has(path)) throw new Error('Bundle has an unsafe or duplicate path');
    total += file.size;
    if (total > MAX_BYTES) throw new Error('Bundle exceeds the 64 MiB browser import limit');
    byPath.set(path, file);
  }
  const readJson = async path => {
    const file = byPath.get(path);
    if (!file || file.size > MAX_BYTES) throw new Error(`Missing or oversized ${path}`);
    try { return JSON.parse(await file.text()); } catch { throw new Error(`Invalid JSON in ${path}`); }
  };
  const inventory = await readJson('bundle.json');
  if (inventory.schema_version !== 1 || !Array.isArray(inventory.artifacts)) throw new Error('Unsupported bundle inventory');
  const listed = new Map();
  for (const item of inventory.artifacts) {
    if (!safePath(item.path) || listed.has(item.path) || !/^[a-f0-9]{64}$/.test(item.sha256)) throw new Error('Invalid bundle inventory entry');
    const file = byPath.get(item.path);
    if (!file) throw new Error(`Missing bundle artifact ${item.path}`);
    const digest = [...new Uint8Array(await crypto.subtle.digest('SHA-256', await file.arrayBuffer()))]
      .map(byte => byte.toString(16).padStart(2, '0')).join('');
    if (digest !== item.sha256) throw new Error(`Hash mismatch in ${item.path}`);
    listed.set(item.path, item.sha256);
  }
  if (!listed.has('camera-index.json')) throw new Error('Bundle inventory does not protect camera-index.json');
  const frames = await readJson('camera-index.json');
  if (!Array.isArray(frames) || frames.length < 1) throw new Error('Camera index is empty or invalid');
  for (const frame of frames) {
    if (!safePath(frame.path) || !listed.has(frame.path) || frame.sha256 !== listed.get(frame.path) || frame.encoding !== 'rgb8' ||
      !Number.isSafeInteger(frame.source_time_ns) || frame.source_time_ns < 0 ||
      !Number.isInteger(frame.width_px) || !Number.isInteger(frame.height_px) ||
      frame.width_px < 1 || frame.height_px < 1 || frame.width_px * frame.height_px > MAX_PIXELS ||
      (frame.step_bytes !== undefined && (!Number.isInteger(frame.step_bytes) || frame.step_bytes < frame.width_px * 3 ||
      frame.step_bytes > frame.width_px * 3 + 4096))) throw new Error('Unsupported or invalid RGB8 camera metadata');
    if (frame.step_bytes === undefined) frame.step_bytes = frame.width_px * 3;
    if (typeof frame.clock !== 'string' || (frames[0].clock !== undefined && frame.clock !== frames[0].clock)) throw new Error('Camera frames must use one declared source clock');
    const data = byPath.get(frame.path);
    if (!data || data.size !== frame.step_bytes * frame.height_px) throw new Error('Camera frame byte length does not match dimensions and stride');
    frame.file = data;
  }
  frames.sort((a, b) => a.source_time_ns - b.source_time_ns);
  const telemetryFile = byPath.get('native-telemetry.jsonl');
  frames.nativeTelemetry = [];
  if (telemetryFile) {
    if (!listed.has('native-telemetry.jsonl')) throw new Error('Bundle inventory does not protect native-telemetry.jsonl');
    try {
      frames.nativeTelemetry = (await telemetryFile.text()).split('\n').filter(Boolean).map(line => JSON.parse(line));
    } catch { throw new Error('Invalid JSONL in native-telemetry.jsonl'); }
  }
  return frames;
}

export function drawRgb8(canvas, frame) {
  const bytes = new Uint8Array(frame.file instanceof Uint8Array ? frame.file : frame.file);
  if (bytes.length !== frame.step_bytes * frame.height_px) throw new Error('Camera frame is truncated');
  canvas.width = frame.width_px;
  canvas.height = frame.height_px;
  const ctx = canvas.getContext('2d');
  const image = ctx.createImageData(frame.width_px, frame.height_px);
  for (let y = 0; y < frame.height_px; y++) for (let x = 0; x < frame.width_px; x++) {
    const source = y * frame.step_bytes + x * 3;
    const target = (y * frame.width_px + x) * 4;
    image.data[target] = bytes[source]; image.data[target + 1] = bytes[source + 1];
    image.data[target + 2] = bytes[source + 2]; image.data[target + 3] = 255;
  }
  ctx.putImageData(image, 0, 0);
}

if (typeof document !== 'undefined') {
  const picker = document.getElementById('native-replay-import');
  const status = document.getElementById('native-replay-status');
  const canvas = document.getElementById('native-camera-image');
  const seek = document.getElementById('playback-seek');
  let frames = [], generation = 0, lastSelectedFrame = null;
  const selectAtTimeline = async () => {
    if (!frames.length) return;
    const selectedGeneration = ++generation;
    const first = frames[0].source_time_ns;
    const timeNs = first + Math.round(Number(seek.value) * 1e6);
    let low = 0, high = frames.length;
    while (low < high) { const middle = (low + high) >> 1; if (frames[middle].source_time_ns <= timeNs) low = middle + 1; else high = middle; }
    const frame = frames[Math.max(0, low - 1)];
    if (frame === lastSelectedFrame) return;
    lastSelectedFrame = frame;
    try {
      const payload = new Uint8Array(await frame.file.arrayBuffer());
      if (selectedGeneration !== generation) return;
      drawRgb8(canvas, {...frame, file: payload});
      canvas.hidden = false;
      document.getElementById('native-camera-message').hidden = true;
      document.getElementById('native-camera-status').textContent = 'Verified replay frame';
      document.getElementById('native-camera-topic').textContent = 'Native replay bundle';
      document.getElementById('native-camera-id').textContent = frame.frame_id || '(not supplied)';
      document.getElementById('native-camera-clock').textContent = `${frame.source_time_ns} ns · ${frame.clock}`;
      document.getElementById('native-camera-arrival').textContent = 'Recorded source timestamp';
      document.getElementById('native-camera-recorded').textContent = 'Verified by bundle SHA-256';
      const aligned = frames.nativeTelemetry.filter(sample => sample.simulation_time_mapping?.status === 'identity' &&
        sample.simulation_time_mapping.clock === frame.clock && Number.isSafeInteger(sample.source_time_ms) &&
        sample.source_time_ms * 1e6 <= timeNs && Array.isArray(sample.position_m) && sample.position_m.length === 3 &&
        sample.position_m.every(Number.isFinite) && Array.isArray(sample.velocity_m_s) && sample.velocity_m_s.length === 3 &&
        sample.velocity_m_s.every(Number.isFinite)).at(-1);
      if (aligned) {
        document.getElementById('telemetry-status').textContent = 'Native replay telemetry · same clock declared';
        document.getElementById('native-telemetry-clock').textContent = `${aligned.source_time_ms} ms · ${aligned.source_clock}`;
        document.getElementById('native-telemetry-position').textContent = `${aligned.position_m.map(x => x.toFixed(3)).join(', ')} m · ${aligned.frame}`;
        document.getElementById('native-telemetry-velocity').textContent = `${aligned.velocity_m_s.map(x => x.toFixed(3)).join(', ')} m/s · ${aligned.frame}`;
      } else {
        const unavailable = frames.nativeTelemetry.find(sample => sample.simulation_time_mapping?.status === 'unavailable');
        document.getElementById('telemetry-status').textContent = 'Unavailable · native replay clock not aligned';
        document.getElementById('native-telemetry-clock').textContent = unavailable
          ? `Unavailable · ${unavailable.source_clock} → ${frame.clock} has no verified mapping` : 'No replay telemetry sample at or before camera time';
        document.getElementById('native-telemetry-position').textContent = '—';
        document.getElementById('native-telemetry-velocity').textContent = '—';
      }
      status.textContent = `Verified replay · frame ${low} of ${frames.length} · RGB8 ${frame.width_px} × ${frame.height_px}`;
    } catch (error) { status.textContent = `Replay frame unavailable: ${error.message}`; }
  };
  if (window.aerotracePlayback) window.aerotracePlayback.onCursor = selectAtTimeline;
  picker.addEventListener('change', async () => {
    frames = []; lastSelectedFrame = null; generation++;
    try {
      frames = await validateReplayFiles(picker.files);
      const spanMs = (frames.at(-1).source_time_ns - frames[0].source_time_ns) / 1e6;
      window.aerotracePlayback?.setRecordedDuration(spanMs);
      seek.step = '1';
      const timeLabel = seek.closest('.timeline-track')?.querySelector('label');
      if (timeLabel) timeLabel.firstChild.textContent = 'Native camera simulation time · ';
      const axis = document.querySelector('.plot-axis');
      if (axis) { axis.firstElementChild.textContent = 'camera start'; axis.lastElementChild.textContent = `${(spanMs / 1000).toFixed(3)} s`; }
      const badge = document.getElementById('replay-source-label');
      if (badge) badge.textContent = 'NATIVE CAMERA · FIXTURE PLOT';
      window.aerotraceNativeReplayActive = true;
      status.textContent = `Verified ${frames.length} native camera frames. Telemetry is selected only when the bundle declares a matching simulation clock.`;
      await selectAtTimeline();
    } catch (error) { status.textContent = `Import failed: ${error.message}`; }
  });
  seek.addEventListener('input', selectAtTimeline);
}
