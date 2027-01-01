// Limit backing-store pixels without changing scene geometry or sensor output.
export function observerPixelRatio(preset, deviceRatio) {
  if (preset !== 'low' && preset !== 'standard') throw new Error('Unknown observer quality preset');
  const ratio = Number.isFinite(deviceRatio) && deviceRatio > 0 ? deviceRatio : 1;
  return Math.min(ratio, preset === 'low' ? 1 : 2);
}
