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
const params = new URL(location.href);
let view = params.searchParams.get('view');
if (!groups[view]) view = aliases.get(location.hash.slice(1)) || 'home';
document.body.dataset.toolsView = view;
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
