import { mountTimeline } from './timeline.mjs';
import { mountInvestigation } from './investigation.mjs';
import { mountUlogImport } from './ulog-inspector.mjs';

// Synthetic transport clock. Times are milliseconds relative to the fixture start.
export function createPlayback({ duration = 10000, step = 100, now = () => performance.now() } = {}) {
  if (!Number.isFinite(duration) || duration < 0 || !Number.isFinite(step) || step <= 0) throw new RangeError('Invalid playback bounds');
  let cursor = 0, playing = false, speed = 1, last = 0;
  const clamp = value => Math.max(0, Math.min(duration, value));
  function update() {
    if (playing) {
      const current = now();
      cursor = clamp(cursor + Math.max(0, current - last) * speed);
      last = current;
      if (cursor >= duration) playing = false;
    }
    return state();
  }
  function state() { return { cursor, duration, playing, speed }; }
  return {
    state, update,
    play() { update(); if (cursor < duration) { playing = true; last = now(); } return state(); },
    pause() { update(); playing = false; return state(); },
    seek(value) { if (!Number.isFinite(value)) throw new RangeError('Invalid cursor'); update(); cursor = clamp(value); if (cursor >= duration) playing = false; return state(); },
    step() { update(); playing = false; cursor = clamp(cursor + step); return state(); },
    setSpeed(value) { if (![0.5, 1, 2, 4].includes(value)) throw new RangeError('Invalid speed'); update(); speed = value; return state(); },
  };
}

export function mountPlayback(doc, clock = createPlayback(), recording = null) {
  const play = doc.getElementById('playback-play'), step = doc.getElementById('playback-step');
  const seek = doc.getElementById('playback-seek'), speed = doc.getElementById('playback-speed');
  const status = doc.getElementById('playback-status'), time = doc.getElementById('playback-time');
  let renderTimeline = () => {};
  const renderInvestigation = doc.getElementById('investigation-time') ? mountInvestigation(doc) : () => {};
  function render(state) {
    play.textContent = state.playing ? 'Pause' : 'Play';
    play.setAttribute('aria-label', state.playing ? 'Pause playback' : 'Resume playback');
    play.disabled = !state.playing && state.cursor >= state.duration;
    step.disabled = state.cursor >= state.duration;
    seek.max = state.duration; seek.value = state.cursor;
    seek.setAttribute('aria-valuetext', `${(state.cursor / 1000).toFixed(2)} seconds of ${(state.duration / 1000).toFixed(2)} seconds`);
    time.textContent = `${(state.cursor / 1000).toFixed(2)} / ${(state.duration / 1000).toFixed(2)} s`;
    status.textContent = recording
      ? (state.cursor >= state.duration ? 'End of recorded run · seek back to play or step' : state.playing ? 'Playing recorded run' : 'Paused recorded run')
      : (state.cursor >= state.duration ? 'End of fixture · seek back to play or step' : state.playing ? 'Playing synthetic fixture' : 'Paused synthetic fixture');
    renderTimeline(state);
    renderInvestigation(state);
  }
  play.addEventListener('click', () => render(clock.state().playing ? clock.pause() : clock.play()));
  step.addEventListener('click', () => render(clock.step()));
  seek.addEventListener('input', () => render(clock.seek(Number(seek.value))));
  speed.addEventListener('change', () => render(clock.setSpeed(Number(speed.value))));
  // Shortcuts only apply outside editable controls; native range and button keys remain intact.
  doc.addEventListener('keydown', event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || /^(INPUT|SELECT|TEXTAREA|BUTTON|A|SUMMARY)$/.test(event.target.tagName) || event.target.isContentEditable) return;
    if (event.code === 'Space') { event.preventDefault(); render(clock.state().playing ? clock.pause() : clock.play()); }
    else if (event.key === 'ArrowRight') { event.preventDefault(); render(clock.step()); }
    else if (event.key === 'Home') { event.preventDefault(); render(clock.seek(0)); }
    else if (event.key === 'End') { event.preventDefault(); render(clock.seek(clock.state().duration)); }
  });
  if (doc.getElementById('timeline-plot')) renderTimeline = mountTimeline(doc, value => render(clock.seek(value)), recording);
  render(clock.state());
  function tick() { render(clock.update()); requestAnimationFrame(tick); }
  requestAnimationFrame(tick);
}
if (typeof document !== 'undefined') mountPlayback(document);
if (typeof document !== 'undefined') mountUlogImport(document);
