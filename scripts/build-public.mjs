import { cp, mkdir, mkdtemp, readFile, rm, stat } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
import { dirname, join, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { scanPublicTree } from './public-privacy.mjs';
import { writeBuildManifest } from './build-manifest.mjs';
import { buildPublicOutput } from './transactional-public-output.mjs';

// The provenance manifest is also the build's explicit file allowlist. This
// keeps the rights gate and the copied files from drifting apart.
const publicAssets = JSON.parse(await (await import('node:fs/promises')).readFile(
  'scene/manifests/public-assets.json', 'utf8'));
const files = publicAssets.files.map(asset => asset.path)
  .filter(path => !publicAssets.recursive.some(directory => path.startsWith(`${directory}/`)));
const output = resolve('dist/public');
const packageJson = JSON.parse(await (await import('node:fs/promises')).readFile('package.json', 'utf8'));
const expectedNode = packageJson.engines.node;
const expectedNpm = packageJson.engines.npm;
const actualNpm = process.env.npm_config_user_agent?.match(/npm\/(\S+)/)?.[1];
if (process.version !== `v${expectedNode}` || actualNpm !== expectedNpm) {
  throw new Error(`Build requires Node ${expectedNode} and npm ${expectedNpm}; found ${process.version} and ${actualNpm ?? 'unknown npm'}`);
}
await buildPublicOutput(output, {
  generate: async stage => {
    // Keep the rights gate intact and run it before copying any public inputs.
    execFileSync('python3', ['scripts/validate_assets.py'], {stdio: 'inherit'});
    await Promise.all([stat('web/index.html'), ...files.map(file => stat(file))]);
    for (const directory of publicAssets.recursive) {
      await cp(directory, `${stage}/${directory}`, {recursive: true});
    }
    for (const file of files) {
      const destination = `${stage}/${file}`;
      await mkdir(dirname(destination), {recursive: true});
      await cp(file, destination);
    }
    // Replace any recursively copied or stale preset directories with a
    // verified, isolated build of the explicitly declared seed set.
    const presetStage = await mkdtemp(join(tmpdir(), 'aerotrace-presets-'));
    try {
      const generated = join(presetStage, 'scenarios');
      execFileSync('python3', ['-m', 'scripts.build_declared_presets', '--output', generated], {stdio: 'inherit'});
      const scenarios = resolve(stage, 'web/public/scenarios');
      await rm(scenarios, {recursive: true, force: true});
      await mkdir(dirname(scenarios), {recursive: true});
      const index = JSON.parse(await readFile(join(generated, 'index.json'), 'utf8'));
      await mkdir(join(scenarios, index.layout), {recursive: true});
      await cp(join(generated, 'index.json'), join(scenarios, 'index.json'));
      for (const seed of index.seeds) {
        await cp(join(generated, String(seed)), join(scenarios, index.layout, String(seed)), {recursive: true});
      }
    } finally {
      await rm(presetStage, {recursive: true, force: true});
    }
  },
  validate: async stage => {
    const privacyFindings = await scanPublicTree(stage);
    if (privacyFindings.length) {
      console.error(`Public privacy scan found ${privacyFindings.length} finding(s):`);
      for (const finding of privacyFindings) console.error(`${finding.path}: ${finding.category}`);
      throw new Error('Refusing to complete public build with privacy findings');
    }
    await writeBuildManifest(stage, {
      releaseVersion: packageJson.version,
      nodeVersion: process.version,
      npmVersion: actualNpm
    });
  }
});
console.log(`Static synthetic workstation ${packageJson.version} built at dist/public/web/`);
