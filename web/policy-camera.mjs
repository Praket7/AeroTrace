// Only explicit delivered frames in a common simulation-time domain are accepted.
export function cameraState(frame, queryTimeMs, maxAgeMs) {
  if (!frame || frame.role !== 'delivered_policy_input' ||
      typeof frame.source !== 'string' || !frame.source.trim() ||
      typeof frame.deliveryId !== 'string' || !frame.deliveryId.trim() ||
      !Number.isFinite(frame.captureTimeMs) || frame.captureTimeMs < 0 ||
      !Number.isFinite(frame.deliveryTimeMs) || frame.deliveryTimeMs < frame.captureTimeMs ||
      !Number.isFinite(queryTimeMs) || queryTimeMs < frame.deliveryTimeMs ||
      !Number.isFinite(maxAgeMs) || maxAgeMs < 0 ||
      !Number.isInteger(frame.width) || !Number.isInteger(frame.height) ||
      frame.width < 1 || frame.height < 1 || frame.width * frame.height > 4096 * 4096 ||
      !Array.isArray(frame.rgb) || frame.rgb.length !== frame.width * frame.height * 3 ||
      !frame.rgb.every(x => Number.isInteger(x) && x >= 0 && x <= 255)) return {status: 'missing'};
  const ageMs = queryTimeMs - frame.captureTimeMs;
  return {status: ageMs > maxAgeMs ? 'stale' : 'available', ageMs, frame};
}

export function renderCamera(document, frame, queryTimeMs, maxAgeMs) {
  const state = cameraState(frame, queryTimeMs, maxAgeMs);
  const get = id => document.getElementById(`camera-${id}`);
  const inspect = document.getElementById('frame-inspect');
  const panel = document.getElementById('frame-provenance');
  if (inspect && panel) {
    panel.hidden = true;
    inspect.disabled = state.status === 'missing' || typeof frame.captureId !== 'string' || !frame.captureId.trim() || !Array.isArray(frame.operations) || !frame.operations.every(x => typeof x === 'string' && x.trim());
    inspect.title = inspect.disabled ? 'Frame provenance is unavailable' : '';
    inspect.onclick = () => {
      const set = (id, value) => { document.getElementById(`provenance-${id}`).textContent = value; };
      set('capture-id', frame.captureId);
      set('capture-time', `${frame.captureTimeMs} ms sim`);
      set('delivery-time', `${frame.deliveryTimeMs} ms sim`);
      set('delivery-age', `${frame.deliveryTimeMs - frame.captureTimeMs} ms`);
      set('operations', frame.operations.length ? frame.operations.join(' → ') : 'None recorded');
      panel.hidden = false;
    };
  }
  const canvas = get('image');
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  canvas.hidden = state.status === 'missing';
  get('message').hidden = state.status !== 'missing';
  get('status').textContent = {missing: 'Missing', stale: 'Stale', available: 'Available'}[state.status];
  for (const id of ['source', 'id', 'capture', 'age']) get(id).textContent = '—';
  if (state.status === 'missing') return state;
  const f = state.frame;
  canvas.width = f.width; canvas.height = f.height;
  const image = ctx.createImageData(f.width, f.height);
  for (let i = 0; i < f.width * f.height; i++) {
    image.data.set([...f.rgb.slice(i * 3, i * 3 + 3), 255], i * 4);
  }
  ctx.putImageData(image, 0, 0);
  get('source').textContent = f.source;
  get('id').textContent = f.deliveryId;
  get('capture').textContent = `${f.captureTimeMs} ms sim`;
  get('age').textContent = `${state.ageMs} ms at sample`;
  return state;
}

// This demonstration is a fixed synthetic invocation, not a running clock or replay.
if (typeof document !== 'undefined') {
  fetch('../fixtures/policy-camera-delivered.json').then(response => {
    if (!response.ok) throw new Error('fixture unavailable');
    return response.json();
  }).then(sample => renderCamera(document, sample.frame, sample.queryTimeMs, sample.maxAgeMs))
    .catch(() => renderCamera(document, null, 0, 0));
}
