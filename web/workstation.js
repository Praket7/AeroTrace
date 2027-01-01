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
