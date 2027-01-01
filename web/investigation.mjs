// Hand-authored scenario coordinates, not a recording or policy execution.
export const investigationFixture = [
  {time: 2000, captureId: 'fixture-capture-1', deliveryId: 'fixture-delivery-1', captureTime: 1900, deliveryTime: 2000,
   original: [24, 64, 128, 220], delivered: [24, 64, 128, 220],
   decision: 'Hold position', truePosition: [1, 2, -2], estimatedPosition: [1.1, 1.9, -2.1], event: 'Synthetic policy decision'},
  {time: 6000, event: 'Synthetic perturbation'}
];

export function investigationAt(time, data = investigationFixture) {
  return data.find(item => item.time === time) ?? null;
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
    get('relationship').textContent = item?.decision ? 'Fixture declares this delivery as the decision input. No recorded policy execution or measured pose relationship is established.' : 'Frame, decision and pose relationships are unsupported at this time.';
  };
}
