import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp, mkdir, readFile, readdir, rm, writeFile, symlink} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {buildPublicOutput} from '../../scripts/transactional-public-output.mjs';

async function fixture(t) {
  const root = await mkdtemp(join(tmpdir(), 'aerotrace-public-transaction-'));
  t.after(() => rm(root, {recursive: true, force: true}));
  return {root, output: join(root, 'dist', 'public')};
}

test('generation failure preserves the prior output and removes staging and lock', async t => {
  const {root, output} = await fixture(t);
  await mkdir(output, {recursive: true});
  await writeFile(join(output, 'old.txt'), 'last good build');
  await assert.rejects(buildPublicOutput(output, {
    generate: async stage => { await writeFile(join(stage, 'partial.txt'), 'partial'); throw new Error('generation failed'); },
    validate: async () => assert.fail('validation must not run')
  }), /generation failed/);
  assert.equal(await readFile(join(output, 'old.txt'), 'utf8'), 'last good build');
  assert.deepEqual(await readdir(join(root, 'dist')), ['public']);
});

test('validation failure preserves the prior output and removes staging and lock', async t => {
  const {root, output} = await fixture(t);
  await mkdir(output, {recursive: true});
  await writeFile(join(output, 'old.txt'), 'last good build');
  await assert.rejects(buildPublicOutput(output, {
    generate: stage => writeFile(join(stage, 'candidate.txt'), 'candidate'),
    validate: async () => { throw new Error('privacy failure'); }
  }), /privacy failure/);
  assert.equal(await readFile(join(output, 'old.txt'), 'utf8'), 'last good build');
  assert.deepEqual(await readdir(join(root, 'dist')), ['public']);
});

test('successful build replaces prior output and removes transaction paths', async t => {
  const {root, output} = await fixture(t);
  await mkdir(output, {recursive: true});
  await writeFile(join(output, 'old.txt'), 'old');
  await buildPublicOutput(output, {
    generate: stage => writeFile(join(stage, 'new.txt'), 'complete'),
    validate: async stage => assert.equal(await readFile(join(stage, 'new.txt'), 'utf8'), 'complete')
  });
  assert.equal(await readFile(join(output, 'new.txt'), 'utf8'), 'complete');
  await assert.rejects(readFile(join(output, 'old.txt')));
  assert.deepEqual(await readdir(join(root, 'dist')), ['public']);
});

test('symlinked output is rejected without touching its target', async t => {
  const {root, output} = await fixture(t);
  const target = join(root, 'unrelated');
  await mkdir(target);
  await mkdir(join(root, 'dist'));
  await writeFile(join(target, 'keep.txt'), 'keep');
  await symlink(target, output);
  await assert.rejects(buildPublicOutput(output, {
    generate: async () => assert.fail('generation must not run'),
    validate: async () => {}
  }), /symlinked public output/);
  assert.equal(await readFile(join(target, 'keep.txt'), 'utf8'), 'keep');
  assert.deepEqual(await readdir(join(root, 'dist')), ['public']);
});
