// Hand-authored scenario coordinates, not a recording or policy execution.
export const investigationFixture = [
  {time: 2000, captureId: 'fixture-capture-1', deliveryId: 'fixture-delivery-1', captureTime: 1900, deliveryTime: 2000,
   original: [24, 64, 128, 220], delivered: [24, 64, 128, 220],
   decision: 'Hold position', truePosition: [1, 2, -2], estimatedPosition: [1.1, 1.9, -2.1], event: 'Synthetic policy decision',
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

export function investigationAt(time, data = investigationFixture) {
  return data.find(item => item.time === time) ?? null;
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
    const item = investigationAt(state.cursor);
    get('time').textContent = `${(state.cursor / 1000).toFixed(2)} s simulation time`;
    image('original', item?.original); image('delivered', item?.delivered);
    get('frames').textContent = item?.captureId ? `Capture ${item.captureId} at ${item.captureTime} ms → delivery ${item.deliveryId} at ${item.deliveryTime} ms; fixture declares no transform.` : 'No frame pair at this exact time.';
    get('decision').textContent = item?.decision ? `${item.decision} (synthetic output)` : 'No decision at this exact time.';
    const pose = value => value ? `${value.map(x => x.toFixed(2)).join(', ')} m` : 'Unavailable at this exact time';
    get('true').textContent = pose(item?.truePosition);
    get('estimated').textContent = pose(item?.estimatedPosition);
    get('event').textContent = item?.event ?? 'No event at this exact time.';
    const alignment = item?.alignments?.map(value => formatAlignment(value, state.cursor)).join(' ') ??
      'No source-to-simulation clock mapping at this exact time.';
    get('alignment').textContent = alignment;
    get('relationship').textContent = item?.decision ? 'Fixture declares this delivery as the decision input. No recorded policy execution or measured pose relationship is established.' : 'Frame, decision and pose relationships are unsupported at this time.';
  };
}
