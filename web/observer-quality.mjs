// Observer-only settings; these do not configure the policy camera.
export const MATERIAL_PRESETS = Object.freeze({
  low: Object.freeze({textureSize: 32, shadowSize: 0}),
  standard: Object.freeze({textureSize: 64, shadowSize: 512}),
  high: Object.freeze({textureSize: 128, shadowSize: 1024}),
});
export function observerPixelRatio(preset, deviceRatio) {
  if (!Object.hasOwn(MATERIAL_PRESETS, preset)) throw new Error('Unknown observer quality preset');
  const ratio = Number.isFinite(deviceRatio) && deviceRatio > 0 ? deviceRatio : 1;
  return Math.min(ratio, preset === 'low' ? 1 : 2);
}
