import { cp, mkdir, rm, writeFile } from 'node:fs/promises';
import { build } from 'esbuild';
import { resolve } from 'node:path';
import { execFileSync } from 'node:child_process';

const root = resolve('dist/vercel-output');
await rm(root, { recursive: true, force: true });
execFileSync('npm', ['run', 'build'], { stdio: 'inherit' });
await mkdir(`${root}/static`, { recursive: true });
await cp('dist/public', `${root}/static`, { recursive: true });
const functionDir = `${root}/functions/api/live.func`;
await mkdir(functionDir, { recursive: true });
await build({ entryPoints: ['api/live.mjs'], outfile: `${functionDir}/index.js`, bundle: true, platform: 'node', target: 'node24', format: 'cjs', packages: 'bundle' });
await writeFile(`${functionDir}/.vc-config.json`, JSON.stringify({ runtime: 'nodejs24.x', handler: 'index.js', launcherType: 'Nodejs', shouldAddHelpers: true, supportsResponseStreaming: true }));
await writeFile(`${root}/config.json`, JSON.stringify({ version: 3, routes: [{ src: '^/api/live$', dest: '/api/live' }, { handle: 'filesystem' }, { src: '^/$', status: 307, headers: { Location: '/web/index.html' } }] }));
console.log('Vercel Build Output API package created at dist/vercel-output');
