// Fixture samples use local NED metres; the observer uses world ENU metres.
export function baselineSample(samples, timeMs) {
  const sample = samples.find(([time]) => time === timeMs);
  if (!sample) return null;
  const [north, east, down] = sample[1];
  return {timeMs, ned: [north, east, down], enu: [east, north, -down]};
}

export function validatePublicDemoBundle(bundle) {
  if (!bundle || bundle.schema_version !== 1 || bundle.evidence_kind !== 'recorded') throw new Error('expected schema_version 1 recorded bundle');
  const p = bundle.provenance, r = bundle.rights;
  if (!p || typeof p.source_url !== 'string' || !/^https:\/\//.test(p.source_url) || typeof p.recording_id !== 'string' || !p.recording_id.trim()) throw new Error('provenance requires recording_id and HTTPS source_url');
  if (!r || typeof r.license !== 'string' || !r.license.trim() || typeof r.redistribution !== 'string' || !r.redistribution.trim()) throw new Error('rights requires license and redistribution terms');
  if (!Array.isArray(bundle.samples) || bundle.samples.length < 1) throw new Error('samples must be a nonempty array');
  let previous = -Infinity;
  for (const sample of bundle.samples) {
    if (!Array.isArray(sample) || sample.length !== 2 || !Number.isSafeInteger(sample[0]) || sample[0] <= previous || !Array.isArray(sample[1]) || sample[1].length !== 3 || !sample[1].every(Number.isFinite)) throw new Error('samples must contain increasing integer milliseconds and finite local-NED metre triples');
    previous = sample[0];
  }
  return {samples: bundle.samples, recordingId: p.recording_id, sourceUrl: p.source_url, license: r.license, redistribution: r.redistribution};
}
