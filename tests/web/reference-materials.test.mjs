import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {metricPlaneRepeat, planeUvToMetres} from '../../web/metric-texture.mjs';

const root = new URL('../../scene/reference-materials/', import.meta.url);
test('reference material files match their provenance manifest', async () => {
  const manifest = JSON.parse(await readFile(new URL('manifest.json', root), 'utf8'));
  assert.equal(manifest.license, 'CC0');
  assert.equal(manifest.used_by_courtyard_observer, true);
  const entries = Object.values(manifest.assets).flatMap(asset => Object.values(asset.maps))
    .concat(Object.entries(manifest.generated).map(([file, record]) => ({file, ...record})));
  for (const {file, sha256, bytes} of entries) {
    const data = await readFile(new URL(file, root));
    assert.equal(data.length, bytes, file);
    assert.equal(createHash('sha256').update(data).digest('hex'), sha256, file);
  }
});

test('courtyard plane maps repeat at the recorded metre scale with +X/+Y orientation', async () => {
  assert.deepEqual(metricPlaneRepeat(36, 30, 2.09, 2.09), [36 / 2.09, 30 / 2.09]);
  assert.deepEqual(metricPlaneRepeat(4.5, 30, 2.09, 2.09), [4.5 / 2.09, 30 / 2.09]);
  assert.deepEqual(planeUvToMetres(0, 0, 36, 30), [0, 0]);
  assert.deepEqual(planeUvToMetres(1, 0, 36, 30), [36, 0]);
  assert.deepEqual(planeUvToMetres(0, 1, 36, 30), [0, 30]);
  assert.throws(() => metricPlaneRepeat(36, 30, 0, 2.09), RangeError);
  const source = await readFile(new URL('../../web/reference-courtyard.mjs', import.meta.url), 'utf8');
  assert.match(source, /metricPlaneSurface\('concrete_floor',36,30,2\.09,2\.09/);
  assert.match(source, /metricPlaneSurface\('asphalt_01',4\.5,30,2\.09,2\.09/);
  assert.match(source, /metricPlaneSurface\('asphalt_01',15\.25,7\.5,2\.09,2\.09/);
});
