function el(id) { return document.getElementById(id); }
function startHostedLive() {
  const stage = el('native-live-stage');
  const badge = el('native-live-badge');
  const message = el('native-live-message');
  const image = el('hosted-live-image');
  const inspector = el('native-live-inspector');
  const arrivalLabel = el('hosted-live-arrival-label');
  if (arrivalLabel?.firstChild) arrivalLabel.firstChild.textContent = 'Server receipt time · UTC ';
  const preview = el('native-preview-toggle');
  let active = false;
  preview?.addEventListener('click', () => {
    document.body.classList.toggle('native-show-preview');
    preview.setAttribute('aria-pressed', String(document.body.classList.contains('native-show-preview')));
  });
  async function poll() {
    if (active) return;
    active = true;
    try {
      const response = await fetch('/api/live', { cache: 'no-store' });
      const data = await response.json();
      if (!response.ok || data.status !== 'live') throw new Error('offline');
      image.src = `data:image/jpeg;base64,${data.image.base64}`;
      image.hidden = false; message.hidden = true; stage.hidden = false; inspector.hidden = false;
      badge.textContent = 'LIVE';
      el('native-live-topic').textContent = 'Published Gazebo camera';
      el('native-live-frame').textContent = data.image.frame_id || '(not supplied)';
      el('native-live-clock').textContent = `${data.image.source_time_ns} ns · ${data.image.source_clock}`;
      el('native-live-arrival').textContent = data.received_at;
      const t = data.telemetry;
      const fmt = v => v.map(n => Number(n).toFixed(3)).join(', ');
      el('native-position-main').textContent = fmt(t.position_m);
      el('native-velocity-main').textContent = fmt(t.velocity_m_s);
      el('native-speed-main').textContent = Math.hypot(...t.velocity_m_s).toFixed(3);
      el('native-clock-main').textContent = `${t.source_time_ms} ms · ${t.source_clock}`;
      el('native-arrival-main').textContent = data.received_at;
      el('native-telemetry-status').textContent = 'LIVE';
    } catch {
      image.hidden = true; image.removeAttribute('src'); message.hidden = false;
      message.textContent = 'Hosted live stream offline · no recent simulator snapshot';
      stage.hidden = false; inspector.hidden = false; badge.textContent = 'OFFLINE';
      el('native-telemetry-status').textContent = 'offline';
      for (const id of ['native-position-main', 'native-velocity-main', 'native-speed-main', 'native-clock-main', 'native-arrival-main']) el(id).textContent = '—';
    } finally { active = false; }
  }
  document.body.classList.add('native-live-mode');
  if (el('studio-view-label')) el('studio-view-label').textContent = 'Hosted simulator snapshot';
  poll(); setInterval(poll, 2000);
}
const mode = new URL(location.href).searchParams.get('live');
if (mode === 'enabled' || (mode !== 'preview' && location.hostname !== 'localhost' && location.hostname !== '127.0.0.1' && location.hostname !== '::1' && location.protocol === 'https:')) startHostedLive();
