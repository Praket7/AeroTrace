const LAYOUT = 'courtyard-props-v1';
const GENERATOR = 'scenario-preset-v1';

async function digest(bytes) {
  const hash = await crypto.subtle.digest('SHA-256', bytes);
  return [...new Uint8Array(hash)].map(value => value.toString(16).padStart(2, '0')).join('');
}

function identity(report) {
  return {
    schema_version: report.schema_version,
    generator_version: report.generator_version,
    layout: report.layout,
    seed: report.seed,
    source_manifest_sha256: report.source_manifest_sha256,
    variation: report.variation,
    scene_sha256: report.scene_sha256
  };
}

export async function validatePreset(report, browserSceneBytes, expectedSeed, expectedSourceManifestSha256) {
  if (!report || report.schema_version !== 1 || report.generator_version !== GENERATOR ||
      report.layout !== LAYOUT || !Number.isInteger(report.seed) || report.seed < 0 ||
      report.seed > 0xffffffff || report.seed !== expectedSeed ||
      !/^[0-9a-f]{64}$/.test(report.source_manifest_sha256 ?? '') ||
      !/^[0-9a-f]{64}$/.test(report.identity_sha256 ?? '') ||
      !report.variation || report.variation.object_id !== 'cabinet_3' ||
      report.variation.axis !== 'east' || ![-0.3, -0.1, 0.1, 0.3].includes(report.variation.offset_m) ||
      !report.scene_sha256 || !/^[0-9a-f]{64}$/.test(report.scene_sha256['browser-scene.json'] ?? '')) {
    throw new Error('Preset provenance or selected seed is invalid');
  }
  // Python emits sorted compact JSON recursively; canonicalize nested records too.
  const canonical = value => Array.isArray(value) ? `[${value.map(canonical).join(',')}]` :
    value && typeof value === 'object' ? `{${Object.keys(value).sort().map(key => `${JSON.stringify(key)}:${canonical(value[key])}`).join(',')}}` : JSON.stringify(value);
  const actualIdentity = await digest(new TextEncoder().encode(canonical(identity(report))));
  if (actualIdentity !== report.identity_sha256) throw new Error('Preset identity hash mismatch');
  if (expectedSourceManifestSha256 && report.source_manifest_sha256 !== expectedSourceManifestSha256) {
    throw new Error('Preset source manifest hash mismatch');
  }
  if (await digest(browserSceneBytes) !== report.scene_sha256['browser-scene.json']) {
    throw new Error('Generated browser scene hash mismatch');
  }
  const description = JSON.parse(new TextDecoder().decode(browserSceneBytes));
  const cabinet = description.objects?.find(object => object.id === 'cabinet_3');
  if (!cabinet || Math.abs(cabinet.center_m[0] - (13 + report.variation.offset_m)) > 1e-9) {
    throw new Error('Generated geometry does not match preset provenance');
  }
  return {description, report};
}

export async function loadPreset(seed, fetcher = fetch) {
  if (!Number.isInteger(seed) || seed < 0 || seed > 0xffffffff) throw new Error('Seed must be an integer in [0, 4294967295]');
  const root = `./public/scenarios/${LAYOUT}/${seed}`;
  const [reportResponse, sceneResponse, sourceResponse] = await Promise.all([
    fetcher(`${root}/preset-report.json`), fetcher(`${root}/browser-scene.json`),
    fetcher('../scene/manifests/courtyard.json')
  ]);
  if (!reportResponse.ok || !sceneResponse.ok) throw new Error(`Preset seed ${seed} is not available in this build`);
  if (!sourceResponse.ok) throw new Error('Canonical courtyard source manifest could not be loaded');
  const report = await reportResponse.json();
  return validatePreset(report, await sceneResponse.arrayBuffer(), seed,
    await digest(await sourceResponse.arrayBuffer()));
}
