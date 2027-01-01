// Fixture samples use local NED metres; the observer uses world ENU metres.
export function baselineSample(samples, timeMs) {
  const sample = samples.find(([time]) => time === timeMs);
  if (!sample) return null;
  const [north, east, down] = sample[1];
  return {timeMs, ned: [north, east, down], enu: [east, north, -down]};
}
