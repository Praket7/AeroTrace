import { mountTimeline } from './timeline.mjs';
import { mountInvestigation } from './investigation.mjs';
import { mountUlogImport } from './ulog-inspector.mjs';

// Playback cursor in milliseconds relative to the loaded timeline start.
export function createPlayback({ durationMs = 10000, stepMs = 100, nowMs = () => performance.now() } = {}) {
  if (!Number.isFinite(durationMs) || durationMs < 0 || !Number.isFinite(stepMs) || stepMs <= 0) throw new RangeError('Invalid playback bounds');
  let cursor = 0, playing = false, speed = 1, last = 0, duration = durationMs;
  const clamp = value => Math.max(0, Math.min(duration, value));
  function update() {
    if (playing) {
      const current = nowMs();
      cursor = clamp(cursor + Math.max(0, current - last) * speed);
      last = current;
      if (cursor >= duration) playing = false;
    }
    return state();
  }
  function state() { return { cursorMs: cursor, durationMs: duration, playing, speed }; }
  return {
    state, update,
    setDuration(value) { if (!Number.isFinite(value) || value < 0) throw new RangeError('Invalid playback duration'); duration = value; cursor = clamp(cursor); return state(); },
    play() { update(); if (cursor < duration) { playing = true; last = nowMs(); } return state(); },
    pause() { update(); playing = false; return state(); },
    seek(valueMs) { if (!Number.isFinite(valueMs)) throw new RangeError('Invalid cursor'); update(); cursor = clamp(valueMs); if (cursor >= duration) playing = false; return state(); },
    step() { update(); playing = false; cursor = clamp(cursor + stepMs); return state(); },
    setSpeed(value) { if (![0.5, 1, 2, 4].includes(value)) throw new RangeError('Invalid speed'); update(); speed = value; return state(); },
  };
}

const PLAYBACK_SOURCES = new Set(['synthetic', 'recorded']);

export function mountPlayback(doc, clock = createPlayback(), recording = null, source = 'synthetic') {
  if (!PLAYBACK_SOURCES.has(source)) throw new TypeError('Playback source must be synthetic or recorded');
  if (recording && source !== 'recorded') throw new TypeError('Recorded streams require explicit recorded provenance');
  if (source === 'recorded' && !recording) throw new TypeError('Recorded provenance requires recorded streams');
  const play = doc.getElementById('playback-play'), step = doc.getElementById('playback-step');
  const seek = doc.getElementById('playback-seek'), speed = doc.getElementById('playback-speed');
  const status = doc.getElementById('playback-status'), time = doc.getElementById('playback-time');
  let playbackSource = source;
  let nativeTimeline = false;
  const fixtureDuration = clock.state().durationMs;
  let renderTimeline = () => {};
  const refresh = state => render(state);
  const renderInvestigation = doc.getElementById('investigation-time') ? mountInvestigation(doc) : () => {};
  function render(state) {
    play.textContent = state.playing ? 'Pause' : 'Play';
    play.setAttribute('aria-label', state.playing ? 'Pause playback' : 'Resume playback');
    play.disabled = !state.playing && state.cursorMs >= state.durationMs;
    step.disabled = state.cursorMs >= state.durationMs;
    seek.max = state.durationMs; seek.value = state.cursorMs;
    seek.setAttribute('aria-valuetext', `${(state.cursorMs / 1000).toFixed(2)} seconds of ${(state.durationMs / 1000).toFixed(2)} seconds`);
    time.textContent = `${(state.cursorMs / 1000).toFixed(2)} / ${(state.durationMs / 1000).toFixed(2)} s`;
    status.textContent = playbackSource === 'recorded'
      ? (state.cursorMs >= state.durationMs ? 'End of recorded run · seek back to play or step' : state.playing ? 'Playing recorded run' : 'Paused recorded run')
      : (state.cursorMs >= state.durationMs ? 'End of fixture · seek back to play or step' : state.playing ? 'Playing synthetic fixture' : 'Paused synthetic fixture');
    if (!nativeTimeline) renderTimeline(state);
    renderInvestigation(state);
    if (typeof window !== 'undefined') window.aerotracePlayback?.onCursor?.(state.cursorMs);
  }
  play.addEventListener('click', () => render(clock.state().playing ? clock.pause() : clock.play()));
  step.addEventListener('click', () => render(clock.step()));
  seek.addEventListener('input', () => render(clock.seek(Number(seek.value))));
  doc.addEventListener('investigation-bookmark-seek', event => {
    if (playbackSource === 'synthetic' && Number.isSafeInteger(event.detail?.cursorMs) && event.detail.cursorMs >= 0 && event.detail.cursorMs <= clock.state().durationMs) render(clock.seek(event.detail.cursorMs));
  });
  speed.addEventListener('change', () => render(clock.setSpeed(Number(speed.value))));
  // Shortcuts only apply outside editable controls; native range and button keys remain intact.
  doc.addEventListener('keydown', event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || /^(INPUT|SELECT|TEXTAREA|BUTTON|A|SUMMARY)$/.test(event.target.tagName) || event.target.isContentEditable) return;
    if (event.code === 'Space') { event.preventDefault(); render(clock.state().playing ? clock.pause() : clock.play()); }
    else if (event.key === 'ArrowRight') { event.preventDefault(); render(clock.step()); }
    else if (event.key === 'Home') { event.preventDefault(); render(clock.seek(0)); }
    else if (event.key === 'End') { event.preventDefault(); render(clock.seek(clock.state().durationMs)); }
  });
  if (doc.getElementById('timeline-plot')) renderTimeline = mountTimeline(doc, value => render(clock.seek(value)), recording);
  render(clock.state());
  if (typeof window !== 'undefined') window.aerotracePlayback = {clock, render: refresh, setRecordedDuration(value) {
    nativeTimeline = true;
    playbackSource = 'recorded';
    clock.setDuration(value);
    const badge = doc.getElementById('replay-source-label');
    if (badge) badge.textContent = 'VERIFIED NATIVE BUNDLE';
    render(clock.seek(0));
  }, setFixtureView() {
    nativeTimeline = false;
    playbackSource = 'synthetic';
    clock.setDuration(fixtureDuration);
    const seekLabel = seek.closest('.timeline-track')?.querySelector('label');
    if (seekLabel) seekLabel.firstChild.textContent = 'Fixture simulation time · ';
    seek.setAttribute('aria-label', 'Seek fixture simulation time');
    const axis = doc.querySelector('.plot-axis');
    if (axis) { axis.firstElementChild.textContent = '0 s'; axis.lastElementChild.textContent = `${(fixtureDuration / 1000).toFixed(0)} s`; }
    const badge = doc.getElementById('replay-source-label');
    if (badge) badge.textContent = 'SYNTHETIC FIXTURE';
    const nativeData = doc.getElementById('timeline-native-data');
    if (nativeData) nativeData.textContent = '';
    const plotLabel = doc.querySelector('.timeline-plot-label');
    if (plotLabel) plotLabel.textContent = 'Down position · local NED (m), simulation time (s)';
    const eventHeading = doc.getElementById('failure-bookmarks')?.parentElement?.querySelector('h3');
    if (eventHeading) eventHeading.textContent = 'Events · synthetic fixture';
    const eventHelp = doc.getElementById('failure-bookmarks')?.parentElement?.querySelector('p.timeline-help');
    if (eventHelp) eventHelp.textContent = 'Failure bookmarks are illustrative labels only. They are not detected outcomes and have no linked cause or run data.';
    render(clock.seek(0));
  }};
  function tick() { render(clock.update()); requestAnimationFrame(tick); }
  requestAnimationFrame(tick);
}
if (typeof document !== 'undefined') mountPlayback(document);
if (typeof document !== 'undefined') mountUlogImport(document);
