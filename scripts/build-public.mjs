import { cp, mkdir, rm, stat } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { scanPublicTree } from './public-privacy.mjs';
import { writeBuildManifest } from './build-manifest.mjs';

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
// Rights and inventory failures must stop publication before the previous build
// is removed or any new files are copied.
execFileSync('python3', ['scripts/validate_assets.py'], {stdio: 'inherit'});
// Check inputs before removing the previous build.
await Promise.all([stat('web/index.html'), ...files.map(file => stat(file))]);
await rm(output, {recursive: true, force: true});
await mkdir(output, {recursive: true});
for (const directory of publicAssets.recursive) {
  await cp(directory, `${output}/${directory}`, {recursive: true});
}
for (const file of files) {
  const destination = `${output}/${file}`;
  await mkdir(dirname(destination), {recursive: true});
  await cp(file, destination);
}
const privacyFindings = await scanPublicTree(output);
if (privacyFindings.length) {
  console.error(`Public privacy scan found ${privacyFindings.length} finding(s):`);
  for (const finding of privacyFindings) console.error(`${finding.path}: ${finding.category}`);
  process.exitCode = 1;
  throw new Error('Refusing to complete public build with privacy findings');
}
await writeBuildManifest(output, {
  releaseVersion: packageJson.version,
  nodeVersion: process.version,
  npmVersion: actualNpm
});
console.log(`Static synthetic workstation ${packageJson.version} built at dist/public/web/`);
