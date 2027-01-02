export const DEFAULT_IMPORT_BYTES = 1024 * 1024 * 1024;
export const MAX_IMPORT_BYTES = 2 * 1024 * 1024 * 1024;
const MAX_FILE_BYTES = 256 * 1024 * 1024;
const MAX_METADATA_FILE_BYTES = 8 * 1024 * 1024;
const MAX_METADATA_BYTES = 32 * 1024 * 1024;
const MAX_PIXELS = 16 * 1024 * 1024;
const safePath = path => typeof path === 'string' && path.length > 0 &&
  !path.startsWith('/') && !path.includes('\\') && path.split('/').every(part => part && part !== '.' && part !== '..');

export async function validateReplayFiles(files, {maxBytes = DEFAULT_IMPORT_BYTES, signal, onProgress = () => {}} = {}) {
  if (!Number.isSafeInteger(maxBytes) || maxBytes < 1 || maxBytes > MAX_IMPORT_BYTES) throw new Error('Import budget must be between 1 byte and 2 GiB');
  const checkCancelled = () => { if (signal?.aborted) throw new Error('Import cancelled'); };
  checkCancelled();
  const entries = [...files];
  const byPath = new Map();
  let total = 0;
  for (const file of entries) {
    checkCancelled();
    const path = file.webkitRelativePath?.split('/').slice(1).join('/') || file.name;
    if (!safePath(path) || byPath.has(path)) throw new Error('Bundle has an unsafe or duplicate path');
    total += file.size;
    if (!Number.isSafeInteger(file.size) || file.size > MAX_FILE_BYTES) throw new Error(`Artifact ${path} exceeds the 256 MiB per-file limit`);
    if (total > maxBytes) throw new Error(`Bundle exceeds selected import budget (${(maxBytes / 1024 / 1024).toFixed(0)} MiB)`);
    byPath.set(path, file);
  }
  const metadataBytes = [...byPath].filter(([path]) => path.endsWith('.json') || path.endsWith('.jsonl')).reduce((sum, [, file]) => sum + file.size, 0);
  if (metadataBytes > MAX_METADATA_BYTES) throw new Error('Bundle metadata exceeds the 32 MiB aggregate limit');
  const readJson = async path => {
    const file = byPath.get(path);
    if (!file || file.size > MAX_METADATA_FILE_BYTES) throw new Error(`Missing or oversized ${path} (8 MiB metadata limit)`);
    checkCancelled();
    try { return JSON.parse(await file.text()); } catch { throw new Error(`Invalid JSON in ${path}`); }
  };
  const inventory = await readJson('bundle.json');
  if (inventory.schema_version !== 1 || !Array.isArray(inventory.artifacts)) throw new Error('Unsupported bundle inventory');
  const listed = new Map();
  let verifiedBytes = byPath.get('bundle.json').size;
  for (const item of inventory.artifacts) {
    checkCancelled();
    if (!safePath(item.path) || listed.has(item.path) || !/^[a-f0-9]{64}$/.test(item.sha256)) throw new Error('Invalid bundle inventory entry');
    const file = byPath.get(item.path);
    if (!file) throw new Error(`Missing bundle artifact ${item.path}`);
    if (file.size > MAX_METADATA_FILE_BYTES && (item.path.endsWith('.json') || item.path.endsWith('.jsonl'))) throw new Error(`Metadata artifact ${item.path} exceeds the 8 MiB per-file limit`);
    const digest = [...new Uint8Array(await crypto.subtle.digest('SHA-256', await file.arrayBuffer()))]
      .map(byte => byte.toString(16).padStart(2, '0')).join('');
    checkCancelled();
    if (digest !== item.sha256) throw new Error(`Hash mismatch in ${item.path}`);
    listed.set(item.path, item.sha256);
    verifiedBytes += file.size;
    onProgress({verifiedBytes, totalBytes: total, path: item.path});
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
  const readJsonLines = async path => {
    const file = byPath.get(path);
    if (!file) return [];
    if (!listed.has(path)) throw new Error(`Bundle inventory does not protect ${path}`);
    try { return (await file.text()).split('\n').filter(Boolean).map(line => JSON.parse(line)); }
    catch { throw new Error(`Invalid JSONL in ${path}`); }
  };
  frames.policyEvents = await readJsonLines('policy-events.jsonl');
  frames.missionEvidence = null;
  if (byPath.has('native-mission-evidence.json')) {
    if (!listed.has('native-mission-evidence.json')) throw new Error('Bundle inventory does not protect native-mission-evidence.json');
    try { frames.missionEvidence = JSON.parse(await byPath.get('native-mission-evidence.json').text()); }
    catch { throw new Error('Invalid JSON in native-mission-evidence.json'); }
    if (!frames.missionEvidence || typeof frames.missionEvidence !== 'object' || !Array.isArray(frames.missionEvidence.decisions) || !Array.isArray(frames.missionEvidence.observed_transitions)) throw new Error('Unsupported native mission evidence');
  }
  const telemetryFile = byPath.get('native-telemetry.jsonl');
  frames.nativeTelemetry = [];
  if (telemetryFile) {
    if (!listed.has('native-telemetry.jsonl')) throw new Error('Bundle inventory does not protect native-telemetry.jsonl');
    checkCancelled();
    try {
      frames.nativeTelemetry = (await telemetryFile.text()).split('\n').filter(Boolean).map(line => JSON.parse(line));
    } catch { throw new Error('Invalid JSONL in native-telemetry.jsonl'); }
  }
  frames.clockMapping = null;
  if (byPath.has('clock-mapping.json')) {
    if (!listed.has('clock-mapping.json')) throw new Error('Bundle inventory does not protect clock-mapping.json');
    try { frames.clockMapping = await readJson('clock-mapping.json'); }
    catch { throw new Error('Invalid JSON in clock-mapping.json'); }
  }
  checkCancelled();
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
  const entry = document.getElementById('native-replay-entry');
  entry?.addEventListener('click', () => { picker?.scrollIntoView({behavior:'smooth', block:'center'}); picker?.focus({preventScroll:true}); });
  const status = document.getElementById('native-replay-status');
  const canvas = document.getElementById('native-camera-image');
  const seek = document.getElementById('playback-seek');
  let frames = [], generation = 0, lastSelectedFrame = null;
  const frameReads = new WeakMap();
  let importController = null;
  const selectAtTimeline = async () => {
    if (!frames.length) return;
    const selectedGeneration = ++generation;
    const first = frames[0].source_time_ns;
    const timeNs = first + Math.round(Number(seek.value) * 1e6);
    let low = 0, high = frames.length;
    while (low < high) { const middle = (low + high) >> 1; if (frames[middle].source_time_ns <= timeNs) low = middle + 1; else high = middle; }
    const frame = frames[Math.max(0, low - 1)];
    const nativePlot = document.getElementById('timeline-native-data');
    if (nativePlot) {
      const decisions = (frames.missionEvidence?.decisions || []).filter(row => row.input_frame_id === frame.frame_id && row.frame_source_time_ns === frame.source_time_ns);
      nativePlot.textContent = decisions.length
        ? `Policy decisions · ${decisions.map(row => `${row.phase || row.status || 'decision'} (${row.frame_source_time_ns} ns · ${frame.clock})`).join('; ')}`
        : 'Policy decisions unavailable at this camera time · no mission decision references this verified frame and timestamp.';
    }
    if (frame === lastSelectedFrame) return;
    status.textContent = `Verified ${frames.length} native camera frames · loading selected frame ${low}`;
    document.getElementById('native-camera-status').textContent = 'Loading verified replay frame';
    try {
      let read = frameReads.get(frame);
      if (!read) {
        read = frame.file.arrayBuffer().then(bytes => new Uint8Array(bytes));
        frameReads.set(frame, read);
        read.catch(() => { if (frameReads.get(frame) === read) frameReads.delete(frame); });
      }
      const payload = await read;
      if (selectedGeneration !== generation) return;
      drawRgb8(canvas, {...frame, file: payload});
      lastSelectedFrame = frame;
      canvas.hidden = false;
      document.getElementById('native-camera-message').hidden = true;
      document.getElementById('native-camera-status').textContent = 'Displayed verified replay frame';
      document.getElementById('native-camera-topic').textContent = 'Native replay bundle';
      document.getElementById('native-camera-id').textContent = frame.frame_id || '(not supplied)';
      document.getElementById('native-camera-clock').textContent = `${frame.source_time_ns} ns · ${frame.clock}`;
      document.getElementById('native-camera-arrival').textContent = 'Recorded source timestamp';
      document.getElementById('native-camera-recorded').textContent = 'Verified by bundle SHA-256';
      const aligned = frames.nativeTelemetry.filter(sample => ['identity', 'verified_conditional'].includes(sample.simulation_time_mapping?.status) &&
        sample.simulation_time_mapping.clock === frame.clock && Number.isSafeInteger(sample.simulation_time_mapping.value_ns) &&
        sample.simulation_time_mapping.value_ns <= timeNs && Array.isArray(sample.position_m) && sample.position_m.length === 3 &&
        sample.position_m.every(Number.isFinite) && Array.isArray(sample.velocity_m_s) && sample.velocity_m_s.length === 3 &&
        sample.velocity_m_s.every(Number.isFinite)).sort((a,b)=>a.simulation_time_mapping.value_ns-b.simulation_time_mapping.value_ns).at(-1);
      if (aligned) {
        const mapped = aligned.simulation_time_mapping;
        document.getElementById('telemetry-status').textContent = mapped.status === 'identity' ? 'Native replay telemetry · same clock declared' : 'Native replay telemetry · verified conditional mapping';
        document.getElementById('native-telemetry-clock').textContent = `${aligned.source_time_ms} ms · ${aligned.source_clock} → ${mapped.value_ns} ns · ${mapped.clock}`;
        document.getElementById('telemetry-clock-mapping').textContent = mapped.status === 'identity' ? 'Identity clock declaration' :
          `Affine · offset ${frames.clockMapping.offset_ns} ns · drift ${frames.clockMapping.drift_ppm.toFixed(2)} ppm · ±${mapped.uncertainty_bound_ns} ns · valid ${frames.clockMapping.valid_source_interval_ns.join('–')} ns`;
        document.getElementById('native-telemetry-position').textContent = `${aligned.position_m.map(x => x.toFixed(3)).join(', ')} m · ${aligned.frame}`;
        document.getElementById('native-telemetry-velocity').textContent = `${aligned.velocity_m_s.map(x => x.toFixed(3)).join(', ')} m/s · ${aligned.frame}`;
      } else {
        const unavailable = frames.nativeTelemetry.find(sample => sample.simulation_time_mapping?.status === 'unavailable');
        document.getElementById('telemetry-status').textContent = 'Unavailable · native replay clock not aligned';
        document.getElementById('native-telemetry-clock').textContent = unavailable
          ? `Unavailable · ${unavailable.source_clock} → ${frame.clock} has no verified mapping` : 'No replay telemetry sample at or before camera time';
        document.getElementById('native-telemetry-position').textContent = '—';
        document.getElementById('native-telemetry-velocity').textContent = '—';
        document.getElementById('telemetry-clock-mapping').textContent = 'No verified mapping covers this timestamp';
      }
      status.textContent = `Verified ${frames.length} native camera frames · displayed frame ${low} · RGB8 ${frame.width_px} × ${frame.height_px}`;
    } catch (error) {
      if (selectedGeneration === generation) {
        document.getElementById('native-camera-status').textContent = 'Replay frame unavailable';
        status.textContent = `Replay frame unavailable: ${error.message}`;
      }
    }
  };
  if (window.aerotracePlayback) window.aerotracePlayback.onCursor = selectAtTimeline;
  picker.addEventListener('change', async () => {
    const selectedFiles = [...picker.files];
    picker.value = '';
    importController?.abort();
    importController = new AbortController();
    const controller = importController;
    frames = []; lastSelectedFrame = null; generation++;
    try {
      const budgetMiB = Math.min(MAX_IMPORT_BYTES / 1024 / 1024, Math.max(1, Number(document.getElementById('native-replay-budget').value) || DEFAULT_IMPORT_BYTES / 1024 / 1024));
      frames = await validateReplayFiles(selectedFiles, {maxBytes: Math.round(budgetMiB * 1024 * 1024), signal: controller.signal,
        onProgress: ({verifiedBytes, totalBytes, path}) => { if (controller === importController) status.textContent = `Verifying ${path} · ${(verifiedBytes / 1024 / 1024).toFixed(1)} / ${(totalBytes / 1024 / 1024).toFixed(1)} MiB`; }});
      if (controller !== importController || controller.signal.aborted) return;
      const spanMs = (frames.at(-1).source_time_ns - frames[0].source_time_ns) / 1e6;
      window.aerotracePlayback?.setRecordedDuration(spanMs);
      seek.step = '1';
      const timeLabel = seek.closest('.timeline-track')?.querySelector('label');
      if (timeLabel) timeLabel.firstChild.textContent = 'Native camera simulation time · ';
      const axis = document.querySelector('.plot-axis');
      if (axis) { axis.firstElementChild.textContent = 'camera start'; axis.lastElementChild.textContent = `${(spanMs / 1000).toFixed(3)} s`; }
      const badge = document.getElementById('replay-source-label');
      if (badge) badge.textContent = 'NATIVE CAMERA · SOURCE DATA';
      const plot = document.getElementById('timeline-plot');
      if (plot) { plot.replaceChildren(plot.querySelector('#timeline-cursor')); plot.setAttribute('aria-label', 'Native replay camera time; no synthetic telemetry plotted.'); }
      for (const id of ['timeline-choices', 'failure-bookmarks']) { const node = document.getElementById(id); if (node) node.replaceChildren(); }
      document.querySelector('.event-filters').hidden = true;
      document.getElementById('event-previous').parentElement.hidden = true;
      const plotLabel = document.querySelector('.timeline-plot-label');
      if (plotLabel) plotLabel.textContent = 'Measured telemetry · unavailable unless a verified native clock mapping is supplied';
      document.querySelector('.timeline > .timeline-help').textContent = 'Native camera seek and playback use camera source time. Telemetry and events appear only with verified mapping; no interpolation or inferred clock offset is used.';
      const eventHeading = document.querySelector('#failure-bookmarks')?.parentElement?.querySelector('h3');
      if (eventHeading) eventHeading.textContent = 'Native replay events';
      const nativePlot = document.getElementById('timeline-native-data');
      if (nativePlot) nativePlot.textContent = frames.policyEvents.length
        ? 'Policy event records are present, but their UTC timestamps have no verified mapping to the camera simulation clock.'
        : 'No clock-aligned native policy or mission events in this bundle.';
      const eventHelp = document.querySelector('#failure-bookmarks')?.parentElement?.querySelector('p.timeline-help');
      if (eventHelp) eventHelp.textContent = 'Mission phase transitions use telemetry or monotonic clocks without a verified camera mapping and are unavailable on this axis.';
      window.aerotraceNativeReplayActive = true;
      status.textContent = `Verified ${frames.length} native camera frames. Telemetry is selected only when the bundle declares a matching simulation clock.`;
      await selectAtTimeline();
      if (controller === importController) importController = null;
    } catch (error) {
      if (controller !== importController) return;
      status.textContent = controller.signal.aborted ? 'Import cancelled.' : `Import failed: ${error.message}`;
    }
  });
  document.getElementById('native-replay-cancel').addEventListener('click', () => {
    if (!importController || importController.signal.aborted) return;
    importController.abort();
    picker.value = '';
    status.textContent = 'Import cancelled.';
  });
  seek.addEventListener('input', selectAtTimeline);
  document.getElementById('native-replay-return')?.addEventListener('click', () => {
    importController?.abort(); frames = []; lastSelectedFrame = null; generation++;
    window.aerotraceNativeReplayActive = false;
    canvas.hidden = true; document.getElementById('native-camera-message').hidden = false;
    document.getElementById('native-camera-message').textContent = 'No native replay frame selected';
    document.getElementById('native-camera-status').textContent = 'Unavailable';
    for (const id of ['native-camera-id','native-camera-clock','native-camera-arrival','native-camera-recorded','native-telemetry-clock','native-telemetry-position','native-telemetry-velocity']) document.getElementById(id).textContent = '—';
    document.getElementById('telemetry-status').textContent = 'No native replay imported';
    document.getElementById('replay-source-label').textContent = 'SYNTHETIC FIXTURE';
    document.querySelector('.timeline > .timeline-help').textContent = 'Synthetic timeline only; observer, camera and inspector telemetry do not follow it. Select a sample or event to seek. No interpolation between samples. Space: play/pause · Right arrow: step 0.1 s · Home/End: seek bounds.';
    document.querySelector('.event-filters').hidden = false;
    document.getElementById('event-previous').parentElement.hidden = false;
    document.getElementById('native-replay-status').textContent = 'Returned to simulation fixture view.';
    picker.value = '';
    window.aerotracePlayback?.setFixtureView?.();
  });
}
