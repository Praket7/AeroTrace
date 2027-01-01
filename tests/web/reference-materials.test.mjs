import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';

const root = new URL('../../scene/reference-materials/', import.meta.url);
test('reference material files match their provenance manifest', async () => {
  const manifest = JSON.parse(await readFile(new URL('manifest.json', root), 'utf8'));
  assert.equal(manifest.license, 'CC0');
  const entries = Object.values(manifest.assets).flatMap(asset => Object.values(asset.maps))
    .concat(Object.entries(manifest.generated).map(([file, record]) => ({file, ...record})));
  for (const {file, sha256, bytes} of entries) {
    const data = await readFile(new URL(file, root));
    assert.equal(data.length, bytes, file);
    assert.equal(createHash('sha256').update(data).digest('hex'), sha256, file);
  }
});
