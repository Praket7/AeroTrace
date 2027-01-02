import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { validatePreset, loadPreset } from '../../web/scenario-preset.mjs';

const root = new URL('../../web/public/scenarios/courtyard-props-v1/42/', import.meta.url);
const report = JSON.parse(await readFile(new URL('preset-report.json', root), 'utf8'));
const scene = await readFile(new URL('browser-scene.json', root));
const sourceManifest = await readFile(new URL('../../scene/manifests/courtyard.json', import.meta.url));

test('loads the selected seed only after verifying provenance and matching geometry', async () => {
  const result = await validatePreset(report, scene, 42);
  assert.equal(result.report.seed, 42);
  assert.equal(result.description.objects.find(object => object.id === 'cabinet_3').center_m[0], 12.9);
  const fetched = await loadPreset(42, async url => url.endsWith('preset-report.json')
    ? {ok: true, json: async () => report}
    : {ok: true, arrayBuffer: async () => {
      const bytes = url.endsWith('browser-scene.json') ? scene : sourceManifest;
      return bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
    }});
  assert.equal(fetched.report.identity_sha256, report.identity_sha256);
});

test('rejects an invalid or mismatched selection and tampered browser geometry', async () => {
  await assert.rejects(validatePreset(report, scene, 43), /selected seed/);
  await assert.rejects(validatePreset(report, scene, 42, '0'.repeat(64)), /source manifest hash mismatch/);
  await assert.rejects(loadPreset(-1), /Seed must be/);
  const tampered = Buffer.from(scene);
  tampered[tampered.length - 2] ^= 1;
  await assert.rejects(validatePreset(report, tampered, 42), /browser scene hash mismatch/);
  await assert.rejects(validatePreset({...report, variation: {...report.variation, offset_m: 0.3}}, scene, 42), /identity hash mismatch/);
});
