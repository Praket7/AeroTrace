// A fixture-configured 3D speed limit; equality is inside the envelope.
export function evaluateSpeedEnvelope(sample) {
  const config = sample?.envelope;
  if (!config || !Number.isFinite(config.maxSpeedMps) || config.maxSpeedMps < 0 ||
      typeof config.source !== 'string' || !config.source.trim()) return {status: 'Unavailable', detail: 'Threshold unavailable'};
  const threshold = `Limit: ${config.maxSpeedMps} m/s · Source: ${config.source}`;
  const velocity = sample?.velocity;
  if (typeof sample?.source !== 'string' || !sample.source.trim() ||
      velocity?.frame !== 'local_ned_m_s' || !Array.isArray(velocity.values) ||
      velocity.values.length !== 3 || !velocity.values.every(Number.isFinite)) {
    return {status: 'Unavailable', detail: `Speed unavailable · ${threshold}`};
  }
  const speed = Math.hypot(...velocity.values);
  if (!Number.isFinite(speed)) return {status: 'Unavailable', detail: `Speed unavailable · ${threshold}`};
  return {status: speed > config.maxSpeedMps ? 'Violation' : 'Within limit',
    detail: `3D speed: ${speed.toFixed(2)} m/s · ${threshold}`};
}

// This display contract accepts only the declared frames and units; it performs no transforms.
export function renderTelemetry(document, sample) {
  const get = id => document.getElementById(`telemetry-${id}`);
  const validSource = sample && typeof sample.source === 'string' && sample.source.trim();
  const vector = (value, frame) => value && value.frame === frame &&
    Array.isArray(value.values) && value.values.length === 3 && value.values.every(Number.isFinite);
  const formatVector = (value, unit) => `${value.values.map(n => n.toFixed(2)).join(', ')} ${unit}`;
  const clock = validSource && Number.isFinite(sample.simTimeMs) && sample.simTimeMs >= 0
    ? `${sample.simTimeMs} ms sim` : '—';
  get('source').textContent = validSource ? sample.source : '—';
  get('clock').textContent = clock;
  document.getElementById('sim-clock').textContent = clock;
  for (const [id, frame, unit] of [
    ['position', 'local_ned_m', 'm'], ['velocity', 'local_ned_m_s', 'm/s'],
    ['attitude', 'body_frd_relative_local_ned_rpy_rad', 'rad']
  ]) {
    const value = validSource && sample[id];
    get(id).textContent = vector(value, frame) ? formatVector(value, unit) : '—';
  }
  get('status').textContent = validSource ? 'Sample' : 'Unavailable';
  const envelope = evaluateSpeedEnvelope(sample);
  get('envelope-status').textContent = envelope.status;
  get('envelope-detail').textContent = envelope.detail;
}

// Fixed synthetic sample; neither its clock nor values advance.
if (typeof document !== 'undefined') {
  fetch('../fixtures/telemetry-inspector-synthetic.json').then(response => {
    if (!response.ok) throw new Error('fixture unavailable');
    return response.json();
  }).then(sample => renderTelemetry(document, sample))
    .catch(() => renderTelemetry(document, null));
}
