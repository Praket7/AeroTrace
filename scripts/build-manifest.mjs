import {createHash} from 'node:crypto';
import {readdir, readFile, writeFile} from 'node:fs/promises';
import {join, relative, resolve} from 'node:path';

export async function createBuildManifest(root, {releaseVersion, nodeVersion, npmVersion}) {
  const files = [];
  async function visit(dir) {
    for (const entry of await readdir(dir, {withFileTypes: true})) {
      const path = join(dir, entry.name);
      if (entry.isDirectory()) await visit(path);
      else if (entry.isFile() && relative(root, path) !== 'build-manifest.json') {
        const bytes = await readFile(path);
        files.push({path: relative(root, path).split('\\').join('/'), bytes: bytes.length,
          sha256: createHash('sha256').update(bytes).digest('hex')});
      }
    }
  }
  await visit(root);
  files.sort((a, b) => a.path.localeCompare(b.path));
  return {schemaVersion: 1, releaseVersion, toolchain: {node: nodeVersion, npm: npmVersion}, files};
}

export async function writeBuildManifest(root, options) {
  const manifest = await createBuildManifest(root, options);
  await writeFile(resolve(root, 'build-manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`);
  return manifest;
}
