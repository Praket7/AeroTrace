import {lstat, mkdir, mkdtemp, rename, rm} from 'node:fs/promises';
import {basename, dirname, join, resolve} from 'node:path';

async function exists(path) {
  try { return await lstat(path); }
  catch (error) { if (error.code === 'ENOENT') return null; throw error; }
}

// Build into a unique sibling and publish only after generation and validation.
// The fixed exclusive lock serializes publishers; unique backup names keep all
// cleanup scoped to paths created by this invocation.
export async function buildPublicOutput(outputPath, {generate, validate}) {
  const output = resolve(outputPath);
  const parent = dirname(output);
  const name = basename(output);
  await mkdir(parent, {recursive: true});
  const lock = join(parent, `.${name}.build-lock`);
  await mkdir(lock); // EEXIST means another build owns the publication lock.
  let stage;
  let backup;
  let movedPrevious = false;
  try {
    const prior = await exists(output);
    if (prior?.isSymbolicLink()) throw new Error(`Refusing symlinked public output: ${output}`);
    if (prior && !prior.isDirectory()) throw new Error(`Public output is not a directory: ${output}`);

    stage = await mkdtemp(join(parent, `.${name}.stage-`));
    await generate(stage);
    await validate(stage);

    // Recheck immediately before touching the publication path.
    const current = await exists(output);
    if (current?.isSymbolicLink()) throw new Error(`Refusing symlinked public output: ${output}`);
    if (current && !current.isDirectory()) throw new Error(`Public output is not a directory: ${output}`);
    if (current) {
      backup = join(parent, `.${name}.backup-${process.pid}-${Date.now()}-${Math.random().toString(16).slice(2)}`);
      await rename(output, backup);
      movedPrevious = true;
    }
    try {
      await rename(stage, output);
      stage = undefined;
    } catch (error) {
      if (movedPrevious) {
        await rename(backup, output);
        backup = undefined;
        movedPrevious = false;
      }
      throw error;
    }
    if (backup) {
      await rm(backup, {recursive: true, force: false});
      backup = undefined;
    }
  } finally {
    if (stage) await rm(stage, {recursive: true, force: true});
    // Restore on unexpected failures after moving the prior output.
    if (movedPrevious && backup && !(await exists(output))) await rename(backup, output);
    if (backup) await rm(backup, {recursive: true, force: true});
    await rm(lock, {recursive: true, force: true});
  }
}
