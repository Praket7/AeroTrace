// The narrow layout exposes one supporting panel at a time.
const panelButtons = document.querySelectorAll('[data-panel]');
for (const button of panelButtons) {
  button.addEventListener('click', () => {
    const opening = button.getAttribute('aria-expanded') !== 'true';
    for (const item of panelButtons) {
      const active = item === button && opening;
      item.setAttribute('aria-expanded', String(active));
      document.getElementById(item.getAttribute('aria-controls')).classList.toggle('is-open', active);
    }
  });
}

// Keep native replay import one action away from the primary workstation.
const nativeReplayEntry = document.getElementById('native-replay-entry');
nativeReplayEntry?.addEventListener('click', () => {
  const legacy = document.getElementById('studio-legacy');
  legacy.open = true;
  const inspectorTab = document.querySelector('[data-panel="inspector"]');
  if (inspectorTab && inspectorTab.getAttribute('aria-expanded') !== 'true') inspectorTab.click();
  const inspector = document.getElementById('inspector-panel');
  inspector?.scrollIntoView({behavior: 'smooth', block: 'start'});
  const picker = document.getElementById('native-replay-import');
  picker?.focus({preventScroll: true});
});
