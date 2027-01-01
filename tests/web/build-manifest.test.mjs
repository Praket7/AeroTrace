import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp, mkdir, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createBuildManifest, writeBuildManifest} from '../../scripts/build-manifest.mjs';

test('versioned build manifest is stable, sorted, and pins each output file', async () => {
  const root = await mkdtemp(join(tmpdir(), 'aerotrace-manifest-'));
  try {
    await mkdir(join(root, 'web'));
    await writeFile(join(root, 'web', 'index.html'), '<h1>synthetic</h1>\n');
    await writeFile(join(root, 'z.txt'), 'last');
    const options = {releaseVersion: '0.1.0', nodeVersion: 'v24.19.0', npmVersion: '11.17.0'};
    const first = await writeBuildManifest(root, options);
    const bytes = await readFile(join(root, 'build-manifest.json'), 'utf8');
    const second = await writeBuildManifest(root, options);
    assert.equal(await readFile(join(root, 'build-manifest.json'), 'utf8'), bytes);
    assert.deepEqual(second, first);
    assert.equal(first.schemaVersion, 1);
    assert.equal(first.releaseVersion, '0.1.0');
    assert.deepEqual(first.files.map(file => file.path), ['web/index.html', 'z.txt']);
    assert.equal(first.files[0].bytes, Buffer.byteLength('<h1>synthetic</h1>\n'));
    assert.match(first.files[0].sha256, /^[a-f0-9]{64}$/);
    await writeFile(join(root, 'z.txt'), 'changed');
    const changed = await createBuildManifest(root, options);
    assert.notEqual(changed.files[1].sha256, first.files[1].sha256);
  } finally {
    await rm(root, {recursive: true, force: true});
  }
});
