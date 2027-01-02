const groups = {
  calibration: ['.inspector-panel'],
  scene: ['.scene-panel', '.viewport'],
  replay: ['.timeline', '.investigation', '.comparison'],
  analysis: ['.comparison', '.investigation'],
  evidence: ['.fidelity'],
  logs: ['.ulog-inspector'],
};
const aliases = new Map([
  ['calibration-title', 'calibration'], ['scene-panel', 'scene'], ['viewport-title', 'scene'],
  ['timeline-title', 'replay'], ['native-replay-import', 'replay'], ['fidelity-title', 'evidence'],
  ['comparison-title', 'analysis'], ['investigation-title', 'analysis'], ['ulog-title', 'logs'],
]);
window.addEventListener('hashchange', () => {
  const target = aliases.get(location.hash.slice(1));
  if (!target) return;
  const next = new URL(location.href);
  if (next.searchParams.get('view') === target) return;
  next.searchParams.set('view', target);
  location.replace(`${next.pathname}${next.search}${next.hash}`);
});
const params = new URL(location.href);
let view = params.searchParams.get('view');
if (!groups[view]) view = aliases.get(location.hash.slice(1)) || 'home';
document.body.dataset.toolsView = view;
const home = document.getElementById('tools-home');
if (home) home.hidden = view !== 'home';
document.querySelectorAll('[data-tools-view]').forEach(link => {
  const target = link.dataset.toolsView;
  link.href = target === 'home' ? './tools.html' : `./tools.html?view=${target}`;
  if (target === view) link.setAttribute('aria-current', 'page');
});
const sectionSelectors = ['.scene-panel', '.viewport', '.inspector-panel', '.timeline', '.fidelity', '.comparison', '.investigation', '.ulog-inspector'];
for (const selector of sectionSelectors) document.querySelectorAll(selector).forEach(panel => {
  panel.hidden = !((groups[view] || []).includes(selector));
});
document.querySelectorAll('.mobile-tabs').forEach(panel => { panel.hidden = true; });
if (view !== 'home') {
  const heading = document.querySelector('.tools-intro h1');
  heading.textContent = view[0].toUpperCase() + view.slice(1);
}
if (view === 'calibration') {
  document.querySelectorAll('.inspector-content > *').forEach(item => { item.hidden = !item.classList.contains('calibration-summary'); });
}
function startHostedToolsStatus() {
  const bar = document.getElementById('hosted-tools-status');
  const badge = document.getElementById('hosted-tools-indicator');
  const receipt = document.getElementById('hosted-tools-receipt');
  const position = document.getElementById('hosted-tools-position');
  const calibrationStatus = document.getElementById('hosted-camera-calibration');
  const calibrationValues = document.getElementById('hosted-camera-calibration-values');
  const registration = document.getElementById('hosted-world-registration');
  if (!bar || !badge || !receipt || !position) return;
  bar.hidden = false;
  let active = false;
  async function poll() {
    if (active) return;
    active = true;
    try {
      const response = await fetch('/api/live', { cache: 'no-store' });
      const data = await response.json();
      const p = data?.telemetry?.position_m;
      if (!response.ok || data?.status !== 'live' || !Array.isArray(p) || p.length !== 3 || !p.every(Number.isFinite) || typeof data.received_at !== 'string' || !Number.isFinite(Date.parse(data.received_at))) throw new Error('offline');
      badge.textContent = 'LIVE';
      badge.dataset.status = 'live';
      receipt.textContent = new Date(data.received_at).toISOString();
      position.textContent = p.map(n => n.toFixed(3)).join(', ');
      const c = data.camera_info;
      const image = data.image;
      const valid = data.camera_info_status?.status === 'live' && c && image && c.image_topic === image.topic &&
        c.frame_id === image.coordinate_frame_id && c.width_px === image.width_px && c.height_px === image.height_px &&
        Array.isArray(c.k) && c.k.length === 9 && c.k.every(Number.isFinite) && Array.isArray(c.distortion) && c.distortion.every(Number.isFinite);
      if (calibrationStatus) calibrationStatus.textContent = valid ? 'Camera intrinsics: fresh hosted Gazebo camera_info · matched' : `Camera intrinsics: unavailable · ${data.camera_info_status?.reason || 'no fresh matching Gazebo camera_info'}`;
      if (calibrationValues) calibrationValues.textContent = valid
        ? `Camera info topic ${c.topic} · image topic ${c.image_topic} · coordinate frame ${c.frame_id} · ${c.width_px} × ${c.height_px} px · fx ${c.k[0].toFixed(2)} px · fy ${c.k[4].toFixed(2)} px · cx ${c.k[2].toFixed(2)} px · cy ${c.k[5].toFixed(2)} px · distortion [${c.distortion.join(', ')}] · received ${c.arrival_utc} UTC · Gazebo transport`
        : 'Hosted camera intrinsics appear only when fresh camera_info matches image topic, coordinate frame and dimensions.';
      if (registration) registration.textContent = 'World ↔ PX4 registration: unavailable · camera intrinsics do not establish world alignment';
    } catch {
      badge.textContent = 'OFFLINE';
      badge.dataset.status = 'offline';
      receipt.textContent = '—';
      position.textContent = '—';
      if (calibrationStatus) calibrationStatus.textContent = 'Camera intrinsics: unavailable · hosted live snapshot is offline';
      if (calibrationValues) calibrationValues.textContent = 'Waiting for a fresh hosted image and matching Gazebo camera_info.';
      if (registration) registration.textContent = 'World ↔ PX4 registration: unavailable · no hosted registration evidence supplied';
    } finally { active = false; }
  }
  poll();
  setInterval(poll, 2000);
}
const hosted = location.protocol === 'https:' && !['localhost', '127.0.0.1', '::1'].includes(location.hostname);
if (hosted && new URL(location.href).searchParams.get('live') !== 'preview') startHostedToolsStatus();
