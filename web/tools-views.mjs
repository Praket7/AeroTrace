const groups = {
  calibration: ['.inspector-panel'],
  scene: ['.scene-panel', '.viewport'],
  replay: ['.timeline'],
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
    } catch {
      badge.textContent = 'OFFLINE';
      badge.dataset.status = 'offline';
      receipt.textContent = '—';
      position.textContent = '—';
    } finally { active = false; }
  }
  poll();
  setInterval(poll, 2000);
}
const hosted = location.protocol === 'https:' && !['localhost', '127.0.0.1', '::1'].includes(location.hostname);
if (hosted && new URL(location.href).searchParams.get('live') !== 'preview') startHostedToolsStatus();
