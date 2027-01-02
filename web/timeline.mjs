// Synthetic samples on a simulation-time axis; null is an intentionally missing sample.
export const samples = [
  {time: 0, value: -1}, {time: 2000, value: -2}, {time: 4000, value: null},
  {time: 6000, value: -4}, {time: 8000, value: -3}, {time: 10000, value: -2}
];
export const events = [
  {time: 2000, type: 'decision', label: 'Synthetic policy decision'},
  {time: 5000, type: 'drop', label: 'Synthetic frame drop'},
  {time: 6000, type: 'decision', label: 'Synthetic policy decision'},
];
// Independent fixture events, not detections from telemetry or a simulated flight.
export const failureBookmarks = [
  {time: 3000, type: 'failure', label: 'Synthetic timeout'},
  {time: 4000, type: 'failure', label: 'Synthetic tracking loss'},
  {time: 7000, type: 'failure', label: 'Synthetic modeled collision'}
];

export function sampleAt(time, data = samples) {
  const sample = data.find(item => item.time === time);
  return sample && Number.isFinite(sample.value) ? sample.value : null;
}

// Select one stream's latest sample at/before the shared replay cursor. The
// caller supplies simulation-time milliseconds after clock mapping. A reset
// changes segment, so earlier samples are never carried across it.
export function recordedViewAt(time, data, maxAge = Infinity) {
  const result = {};
  for (const stream of ['camera', 'telemetry', 'policy']) {
    const entries = (data?.[stream] ?? []).filter(item => item.time <= time)
      .sort((a, b) => a.time - b.time);
    const latest = entries.at(-1);
    if (!latest || time - latest.time > maxAge || latest.missing || latest.value == null) {
      result[stream] = {status: 'missing', time: latest?.time ?? null};
      continue;
    }
    // A reset marker establishes the active segment; data from prior segments
    // must not appear after it, even if still within the freshness window.
    const segment = latest.segment;
    const reset = entries.findLast(item => item.reset === true);
    const activeSegment = reset?.segment ?? segment;
    const current = [...entries].reverse().find(item => item.segment === activeSegment && !item.reset);
    result[stream] = current && time - current.time <= maxAge
      ? {status: 'available', time: current.time, value: current.value}
      : {status: 'missing', time: reset?.time ?? null};
  }
  return result;
}

export function mountTimeline(doc, seek, recording = null) {
  const svg = doc.getElementById('timeline-plot');
  const selected = doc.getElementById('timeline-selected');
  const cursor = doc.getElementById('timeline-cursor');
  const allEvents = [...events, ...failureBookmarks].sort((a, b) => a.time - b.time);
  const ns = 'http://www.w3.org/2000/svg';
  const x = time => 20 + time / 10000 * 960;
  const y = value => 10 + (-value / 5) * 80;
  let previous = null;
  for (const sample of samples) {
    if (!Number.isFinite(sample.value)) { previous = null; continue; }
    if (previous) {
      const line = doc.createElementNS(ns, 'line');
      for (const [key, value] of Object.entries({x1:x(previous.time), y1:y(previous.value), x2:x(sample.time), y2:y(sample.value)})) line.setAttribute(key, value);
      line.setAttribute('class', 'plot-line'); svg.insertBefore(line, cursor);
    }
    const point = doc.createElementNS(ns, 'circle');
    for (const [key, value] of Object.entries({cx:x(sample.time), cy:y(sample.value), r:6})) point.setAttribute(key, value);
    point.setAttribute('class', 'plot-point'); svg.insertBefore(point, cursor);
    previous = sample;
  }
  for (const event of allEvents) {
    const marker = doc.createElementNS(ns, 'line');
    for (const [key, value] of Object.entries({x1:x(event.time), x2:x(event.time), y1:82, y2:98})) marker.setAttribute(key, value);
    marker.setAttribute('class', 'plot-event'); svg.insertBefore(marker, cursor);
  }
  const choices = doc.getElementById('timeline-choices');
  for (const item of [...samples.map(s => ({time:s.time, label: Number.isFinite(s.value) ? `Sample ${s.value} m` : 'Missing sample'})), ...events]) {
    const button = doc.createElement('button');
    button.type = 'button'; button.textContent = `${(item.time / 1000).toFixed(1)} s · ${item.label}`;
    button.addEventListener('click', () => seek(item.time)); choices.appendChild(button);
  }
  const eventList = doc.getElementById('failure-bookmarks');
  const filters = [...doc.querySelectorAll('[data-event-filter]')];
  const activeTypes = new Set(['failure', 'drop', 'decision']);
  const paintEvents = () => {
    eventList.replaceChildren();
    for (const event of allEvents.filter(item => activeTypes.has(item.type))) {
      const button = doc.createElement('button');
      button.type = 'button'; button.dataset.eventTime = String(event.time);
      button.textContent = `${(event.time / 1000).toFixed(3)} s · ${event.type} · ${event.label}`;
      button.addEventListener('click', () => seek(event.time)); eventList.appendChild(button);
    }
  };
  for (const filter of filters) filter.addEventListener('change', () => {
    if (filter.checked) activeTypes.add(filter.value); else activeTypes.delete(filter.value);
    paintEvents();
  });
  const jump = (direction, current = 0) => {
    const target = direction > 0 ? allEvents.find(item => activeTypes.has(item.type) && item.time > current)
      : [...allEvents].reverse().find(item => activeTypes.has(item.type) && item.time < current);
    if (target) seek(target.time);
  };
  doc.getElementById('event-next').addEventListener('click', () => jump(1, lastCursor));
  doc.getElementById('event-previous').addEventListener('click', () => jump(-1, lastCursor));
  let lastCursor = 0;
  paintEvents();
  return state => {
    lastCursor = state.cursorMs;
    const pos = 20 + (state.durationMs > 0 ? state.cursorMs / state.durationMs : 0) * 960; cursor.setAttribute('x1', pos); cursor.setAttribute('x2', pos);
    if (recording) {
      const views = recordedViewAt(state.cursorMs, recording.streams, recording.maxAge ?? Infinity);
      recording.onViews?.(views, state.cursorMs);
      const panel = doc.getElementById('timeline-recorded-views');
      if (panel) panel.textContent = ['camera', 'telemetry', 'policy'].map(name => {
        const view = views[name];
        return `${name}: ${view.status}${view.time === null ? '' : ` at ${(view.time / 1000).toFixed(2)} s`}`;
      }).join(' · ');
      selected.textContent = `${(state.cursorMs / 1000).toFixed(2)} s · recorded stream selection`;
      return;
    }
    const value = sampleAt(state.cursorMs);
    const at = [...events, ...failureBookmarks].filter(event => event.time === state.cursorMs).map(event => event.label).join(', ');
    selected.textContent = `${(state.cursorMs / 1000).toFixed(2)} s · ${value === null ? 'No telemetry sample at cursor' : `Down position: ${value.toFixed(2)} m (local NED)`}${at ? ` · ${at}` : ''}`;
  };
}
