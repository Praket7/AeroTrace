export function sceneObjectMap(description) {
  if (!Array.isArray(description.objects)) throw new Error('Invalid scene objects');
  const objects = new Map();
  for (const object of description.objects) {
    if (typeof object.id !== 'string' || !object.id || objects.has(object.id)) throw new Error('Invalid or duplicate scene object ID');
    objects.set(object.id, object);
  }
  return objects;
}

export function installHierarchy(description, document, eventTarget) {
  const objects = sceneObjectMap(description);
  const body = document.getElementById('scene-objects');
  const properties = document.getElementById('scene-properties');
  const status = document.getElementById('scene-hierarchy-status');
  const buttons = new Map();
  for (const [id] of objects) {
    const row = document.createElement('tr');
    const cell = document.createElement('td');
    const button = document.createElement('button');
    button.type = 'button'; button.textContent = id; button.setAttribute('aria-pressed', 'false');
    button.addEventListener('click', () => select(id, true));
    cell.append(button); row.append(cell); body.append(row); buttons.set(id, button);
  }
  function select(id, notify = false) {
    const object = objects.get(id);
    if (!object) return false;
    for (const [key, button] of buttons) button.setAttribute('aria-pressed', String(key === id));
    properties.replaceChildren();
    const list = document.createElement('dl');
    for (const [name, value] of [['ID', id], ['Center · world ENU', `${object.center_m.join(', ')} m`], ['Size · X, Y, Z', `${object.size_m.join(', ')} m`]]) {
      const term = document.createElement('dt'); term.textContent = name;
      const detail = document.createElement('dd'); detail.textContent = value;
      list.append(term, detail);
    }
    properties.append(list);
    if (notify) eventTarget.dispatchEvent(new CustomEvent('scene-selection', {detail: {id}}));
    return true;
  }
  eventTarget.addEventListener('scene-pick', event => select(event.detail?.id, true));
  status.textContent = `${objects.size} canonical objects · coordinates in world ENU`;
  return {select};
}

if (typeof document !== 'undefined') {
  fetch('./public/scenes/courtyard.json').then(response => {
    if (!response.ok) throw new Error('Scene could not be loaded');
    return response.json();
  }).then(description => installHierarchy(description, document, window)).catch(error => {
    document.getElementById('scene-hierarchy-status').textContent = `Scene hierarchy unavailable: ${error.message}`;
  });
}
