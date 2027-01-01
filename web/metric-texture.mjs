export function metricPlaneRepeat(widthM, heightM, tileWidthM, tileHeightM) {
  if (![widthM, heightM, tileWidthM, tileHeightM].every(Number.isFinite) ||
      widthM <= 0 || heightM <= 0 || tileWidthM <= 0 || tileHeightM <= 0) {
    throw new RangeError('Plane and texture tile dimensions must be positive metres');
  }
  return [widthM / tileWidthM, heightM / tileHeightM];
}

// PlaneGeometry's default UV axes run from its lower-left corner along +X then +Y.
export function planeUvToMetres(u, v, widthM, heightM) {
  return [u * widthM, v * heightM];
}
