import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp, mkdir, writeFile, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {scanPublicTree} from '../../scripts/public-privacy.mjs';

test('public privacy scan flags sensitive fixture content across nested distributable files', async () => {
  const root = await mkdtemp(join(tmpdir(), 'aerotrace-public-privacy-'));
  try {
    await mkdir(join(root, 'nested'));
    await writeFile(join(root, 'nested', 'fixture.json'), JSON.stringify({
      api_key: 'fixture_secret_123456789', latitude: 37.123, longitude: -122.456,
      author_email: 'pilot@example.invalid',
    }));
    await writeFile(join(root, 'nested', 'notes.txt'), 'source: /Users/alice/private/flight.json');
    await writeFile(join(root, 'nested', 'image-meta.txt'), 'GPSLatitude=37.123; GPSLongitude=-122.456');
    const findings = await scanPublicTree(root);
    assert.deepEqual(new Set(findings.map(item => item.category)), new Set([
      'credential-like value', 'global coordinate field', 'identifying metadata field',
      'private local path', 'GPS EXIF metadata',
    ]));
    assert.equal(findings.length, 5);
  } finally { await rm(root, {recursive: true, force: true}); }
});

test('public privacy scan accepts a clean synthetic distributable fixture', async () => {
  const root = await mkdtemp(join(tmpdir(), 'aerotrace-public-clean-'));
  try {
    await writeFile(join(root, 'manifest.json'), '{"frame":"synthetic","position_ned_m":[1,2,3]}');
    assert.deepEqual(await scanPublicTree(root), []);
  } finally { await rm(root, {recursive: true, force: true}); }
});
