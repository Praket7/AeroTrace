import { cp, mkdir, rm, stat } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';

// Keep the source URL layout so the same static files work below any URL prefix.
const files = [
  'scene/material-swatches/concrete-base-color.png',
  'fixtures/policy-camera-delivered.json',
  'fixtures/telemetry-inspector-synthetic.json',
  'fixtures/ulog-summary-synthetic.json',
  'tests/fixtures/synthetic_run/telemetry.jsonl',
  'node_modules/three/build/three.module.js',
  'node_modules/three/build/three.core.js',
  'node_modules/three/examples/jsm/controls/OrbitControls.js',
  'node_modules/three/LICENSE',
  'docs/motion-regression.md', 'docs/projection-calibration.md',
  'docs/baseline-mission.md', 'docs/PRD.md'
];
const output = resolve('dist/public');
// Check inputs before removing the previous build.
await Promise.all([stat('web/index.html'), ...files.map(file => stat(file))]);
await rm(output, {recursive: true, force: true});
await mkdir(output, {recursive: true});
await cp('web', `${output}/web`, {recursive: true});
for (const file of files) {
  const destination = `${output}/${file}`;
  await mkdir(dirname(destination), {recursive: true});
  await cp(file, destination);
}
console.log('Static synthetic workstation built at dist/public/web/');
