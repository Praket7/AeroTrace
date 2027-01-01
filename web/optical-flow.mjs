// Integer-pixel sparse block matching. Coordinates refer to the first image.
export function estimateFlow(first, second, {radius = 2, search = 3, step = 6, minVariance = 20, maxError = 100} = {}) {
  if (!Number.isInteger(radius) || radius < 1 || radius > 8 || !Number.isInteger(search) || search < 1 || search > 8 || !Number.isInteger(step) || step < 1 || step > 32 || !Number.isFinite(minVariance) || minVariance < 0 || !Number.isFinite(maxError) || maxError < 0) throw new Error('Invalid flow settings');
  const h = first.length, w = first[0]?.length;
  if (!w || !h || second.length !== h || ![first, second].every(im => im.every(row => row.length === w && row.every(v => Number.isFinite(v) && v >= 0 && v <= 255)))) throw new Error('Frames must be equally sized rectangular grayscale images in [0, 255]');
  const samples = [];
  for (let y = radius; y < h - radius; y += step) for (let x = radius; x < w - radius; x += step) {
    if (x - radius - search < 0 || x + radius + search >= w || y - radius - search < 0 || y + radius + search >= h) { samples.push({x,y,valid:false,reason:'image boundary'}); continue; }
    const patch = [];
    for (let j = -radius; j <= radius; j++) for (let i = -radius; i <= radius; i++) patch.push(first[y+j][x+i]);
    const mean = patch.reduce((a,b) => a+b, 0) / patch.length;
    const variance = patch.reduce((a,b) => a+(b-mean)**2, 0) / patch.length;
    if (variance < minVariance) { samples.push({x,y,valid:false,reason:'low texture'}); continue; }
    let best = Infinity, dx = 0, dy = 0, ties = 0;
    for (let v = -search; v <= search; v++) for (let u = -search; u <= search; u++) {
      if (x+u-radius < 0 || x+u+radius >= w || y+v-radius < 0 || y+v+radius >= h) continue;
      let error = 0, k = 0;
      for (let j = -radius; j <= radius; j++) for (let i = -radius; i <= radius; i++) error += (patch[k++] - second[y+v+j][x+u+i])**2;
      error /= patch.length;
      if (error < best) { best = error; dx = u; dy = v; ties = 1; } else if (error === best) ties++;
    }
    const reason = best > maxError ? 'high error' : ties > 1 ? 'ambiguous match' : (Math.abs(dx) === search || Math.abs(dy) === search) ? 'search limit' : null;
    samples.push(reason ? {x,y,valid:false,reason} : {x,y,valid:true,dx,dy,error:best});
  }
  return samples;
}
