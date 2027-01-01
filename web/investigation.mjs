// Hand-authored scenario coordinates, not a recording or policy execution.
export const investigationFixture = [
  {time: 2000, captureId: 'fixture-capture-1', deliveryId: 'fixture-delivery-1', captureTime: 1900, deliveryTime: 2000,
   original: [24, 64, 128, 220], delivered: [24, 64, 128, 220],
   decision: 'Hold position', trace: {sourceDeliveryId: 'fixture-delivery-1', confidence: 0.82, startedAt: 1990, completedAt: 2000, reason: 'Marker detected near image center; hold until alignment is stable.'}, truePosition: [1, 2, -2], estimatedPosition: [1.1, 1.9, -2.1], event: 'Synthetic policy decision',
   alignments: [{stream: 'Camera capture', sourceClock: 'camera_device', sourceTimeNs: 1_900_000_000,
     mappedTimeNs: 2_000_000_000, uncertaintyNs: 2_000_000, maxAgeNs: 250_000_000}]},
  {time: 4000, event: 'Synthetic sample with no paired clock anchors', alignments: [
    {stream: 'Camera capture', sourceClock: 'camera_device', sourceTimeNs: 3_900_000_000,
     status: 'unsupported', reason: 'No validated mapping for this source clock.'}]},
  {time: 6000, event: 'Synthetic perturbation', alignments: [
    {stream: 'Camera capture', sourceClock: 'camera_device', sourceTimeNs: 5_400_000_000,
     mappedTimeNs: 5_500_000_000, uncertaintyNs: 2_000_000, maxAgeNs: 250_000_000}]},
  {time: 8000, event: 'Synthetic source-clock reset', alignments: [
    {stream: 'Camera capture', sourceClock: 'camera_device', sourceTimeNs: 500_000_000,
     status: 'unsupported', reason: 'Reset boundary: a new mapping segment is required.'}]}
];

export function validateDecisionTrace(item) {
  const trace = item?.trace;
  if (!trace) return {valid: false, text: 'Trace unavailable: no policy trace evidence at this exact time.'};
  const problems = [];
  if (!item.deliveryId || trace.sourceDeliveryId !== item.deliveryId) problems.push('source frame link does not match the delivered frame');
  if (!Number.isFinite(trace.confidence) || trace.confidence < 0 || trace.confidence > 1) problems.push('confidence unavailable or outside 0–1');
  if (!Number.isSafeInteger(trace.startedAt) || !Number.isSafeInteger(trace.completedAt) || trace.completedAt < trace.startedAt) problems.push('valid decision timing unavailable');
  if (typeof trace.reason !== 'string' || !trace.reason.trim()) problems.push('reason unavailable');
  if (problems.length) return {valid: false, text: `Trace incomplete: ${problems.join('; ')}.`};
  return {valid: true, text: `Source delivery ${trace.sourceDeliveryId}; confidence ${(trace.confidence * 100).toFixed(0)}%; decision time ${trace.startedAt}–${trace.completedAt} ms simulation; reason: ${trace.reason}`};
}

export function investigationAt(time, data = investigationFixture) {
  return data.find(item => item.time === time) ?? null;
}

export const bookmarkStorageKey = 'aerotrace.investigation-bookmarks.v1';
export const bookmarkSchemaVersion = 1;

function validTimestamp(value) {
  return typeof value === 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(value) &&
    Number.isFinite(Date.parse(value)) && new Date(value).toISOString() === value;
}

export function validateBookmarkArchive(value) {
  if (!value || value.schemaVersion !== bookmarkSchemaVersion || value.kind !== 'aerotrace-investigation-bookmarks' ||
      !validTimestamp(value.exportedAt) || !value.provenance || value.provenance.application !== 'AeroTrace' ||
      !Array.isArray(value.bookmarks) || Object.keys(value).some(key => !['kind', 'schemaVersion', 'exportedAt', 'provenance', 'bookmarks'].includes(key)) ||
      Object.keys(value.provenance).some(key => !['application', 'source', 'timestampMeaning'].includes(key))) throw new Error('Unsupported or malformed bookmark archive.');
  const ids = new Set();
  for (const entry of value.bookmarks) {
    if (!entry || typeof entry.id !== 'string' || !entry.id || ids.has(entry.id) ||
        !Number.isSafeInteger(entry.cursorMs) || entry.cursorMs < 0 || !validTimestamp(entry.createdAt) ||
        !validTimestamp(entry.updatedAt) || typeof entry.note !== 'string' || entry.note.length > 2000 ||
        typeof entry.source !== 'string' || !entry.source ||
        Object.keys(entry).some(key => !['id', 'cursorMs', 'note', 'createdAt', 'updatedAt', 'source'].includes(key))) throw new Error('Invalid bookmark entry.');
    ids.add(entry.id);
  }
  return value;
}

export function readBookmarks(storage) {
  try {
    const raw = storage.getItem(bookmarkStorageKey);
    return raw ? validateBookmarkArchive(JSON.parse(raw)).bookmarks : [];
  } catch (error) {
    return {error: error instanceof Error ? error.message : 'Bookmark storage unavailable.'};
  }
}

export function createBookmarkArchive(bookmarks, now = new Date()) {
  return {kind: 'aerotrace-investigation-bookmarks', schemaVersion: bookmarkSchemaVersion,
    exportedAt: now.toISOString(), provenance: {application: 'AeroTrace', source: 'local investigation workspace',
      timestampMeaning: 'bookmark creation and update timestamps are UTC; cursorMs is fixture simulation time'}, bookmarks};
}

export function formatAlignment(alignment, cursorMs) {
  const source = `${alignment.sourceClock} ${alignment.sourceTimeNs} ns`;
  if (alignment.status === 'unsupported' || !Number.isSafeInteger(alignment.mappedTimeNs) ||
      !Number.isSafeInteger(alignment.uncertaintyNs) || alignment.uncertaintyNs < 0) {
    return `${alignment.stream}: source ${source}; mapped simulation time unavailable; uncertainty unavailable. ${alignment.reason ?? 'No validated mapping.'}`;
  }
  const mapped = alignment.mappedTimeNs;
  const cursorNs = cursorMs * 1_000_000;
  const ageNs = cursorNs - mapped;
  const stale = Number.isFinite(alignment.maxAgeNs) && ageNs > alignment.maxAgeNs;
  const status = ageNs < 0 ? 'mapped time is ahead of cursor' : stale ? `STALE (sample age ${ageNs} ns; limit ${alignment.maxAgeNs} ns)` : `fresh (sample age ${ageNs} ns)`;
  return `${alignment.stream}: source ${source}; mapped simulation ${mapped} ns; uncertainty ±${alignment.uncertaintyNs} ns; ${status}.`;
}

export function mountInvestigation(doc) {
  const get = id => doc.getElementById(`investigation-${id}`);
  let storage;
  try { storage = doc.defaultView?.localStorage; } catch { storage = null; }
  let bookmarks = storage ? readBookmarks(storage) : {error: 'Local browser storage unavailable.'};
  const list = () => Array.isArray(bookmarks) ? bookmarks : [];
  const save = () => {
    try { storage.setItem(bookmarkStorageKey, JSON.stringify(createBookmarkArchive(list()))); bookmarks = list(); renderBookmarks(); }
    catch { get('bookmark-status').textContent = 'Could not save locally; check browser storage settings.'; }
  };
  function renderBookmarks() {
    const host = get('bookmarks'); host.replaceChildren();
    list().forEach(entry => {
      const row = doc.createElement('div');
      const jump = doc.createElement('button'); jump.type = 'button'; jump.textContent = `${(entry.cursorMs / 1000).toFixed(3)} s · ${entry.note || 'Bookmark'}`;
      jump.addEventListener('click', () => doc.dispatchEvent(new CustomEvent('investigation-bookmark-seek', {detail: {cursorMs: entry.cursorMs}})));
      const remove = doc.createElement('button'); remove.type = 'button'; remove.textContent = 'Delete';
      remove.setAttribute('aria-label', `Delete bookmark at ${(entry.cursorMs / 1000).toFixed(3)} seconds`);
      remove.addEventListener('click', () => { bookmarks = list().filter(item => item.id !== entry.id); save(); });
      row.append(jump, remove); host.append(row);
    });
  }
  get('bookmark-add').addEventListener('click', () => {
    if (!Array.isArray(bookmarks)) bookmarks = [];
    const now = new Date().toISOString();
    bookmarks = [...bookmarks, {id: globalThis.crypto?.randomUUID?.() ?? `bookmark-${Date.now()}-${Math.random().toString(16).slice(2)}`,
      cursorMs: currentCursor, note: get('bookmark-note').value, createdAt: now, updatedAt: now, source: 'synthetic fixture'}];
    get('bookmark-note').value = ''; save();
  });
  get('bookmark-export').addEventListener('click', () => {
    const blob = new Blob([JSON.stringify(createBookmarkArchive(list()), null, 2)], {type: 'application/json'});
    const link = doc.createElement('a'); link.href = URL.createObjectURL(blob); link.download = 'aerotrace-investigation-bookmarks.json'; link.click(); URL.revokeObjectURL(link.href);
  });
  get('bookmark-import').addEventListener('change', async event => {
    try {
      const archive = validateBookmarkArchive(JSON.parse(await event.target.files[0].text()));
      const merged = new Map(list().map(entry => [entry.id, entry]));
      for (const entry of archive.bookmarks) merged.set(entry.id, entry);
      bookmarks = [...merged.values()]; save(); get('bookmark-status').textContent = `Imported ${archive.bookmarks.length} local bookmarks.`;
    } catch (error) { get('bookmark-status').textContent = `Import rejected: ${error.message}`; }
    event.target.value = '';
  });
  let currentCursor = 0;
  renderBookmarks();
  if (!Array.isArray(bookmarks)) get('bookmark-status').textContent = `${bookmarks.error} Existing stored data was left untouched.`;
  function image(id, pixels) {
    const canvas = get(id), message = get(`${id}-missing`);
    canvas.hidden = !pixels; message.hidden = !!pixels;
    if (!pixels) return;
    const ctx = canvas.getContext('2d');
    const image = ctx.createImageData(2, 2);
    pixels.forEach((value, i) => image.data.set([value, value, value, 255], i * 4));
    ctx.putImageData(image, 0, 0);
  }
  return state => {
    currentCursor = state.cursorMs;
    const item = investigationAt(state.cursorMs);
    get('time').textContent = `${(state.cursorMs / 1000).toFixed(2)} s simulation time`;
    image('original', item?.original); image('delivered', item?.delivered);
    get('frames').textContent = item?.captureId ? `Capture ${item.captureId} at ${item.captureTime} ms → delivery ${item.deliveryId} at ${item.deliveryTime} ms; fixture declares no transform.` : 'No frame pair at this exact time.';
    get('decision').textContent = item?.decision ? `${item.decision} (synthetic output)` : 'No decision at this exact time.';
    get('trace').textContent = validateDecisionTrace(item).text;
    const pose = value => value ? `${value.map(x => x.toFixed(2)).join(', ')} m` : 'Unavailable at this exact time';
    get('true').textContent = pose(item?.truePosition);
    get('estimated').textContent = pose(item?.estimatedPosition);
    get('event').textContent = item?.event ?? 'No event at this exact time.';
    const alignment = item?.alignments?.map(value => formatAlignment(value, state.cursorMs)).join(' ') ??
      'No source-to-simulation clock mapping at this exact time.';
    get('alignment').textContent = alignment;
    get('relationship').textContent = item?.decision ? 'Fixture declares this delivery as the decision input. No recorded policy execution or measured pose relationship is established.' : 'Frame, decision and pose relationships are unsupported at this time.';
  };
}
