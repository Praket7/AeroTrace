import {readFileSync, readdirSync, statSync} from 'node:fs';
import {buildObserverScene} from '../web/observer-scene.mjs';

const read = path => readFileSync(path);
const description = JSON.parse(read('web/public/scenes/courtyard.json'));
const pose = JSON.parse(read('tests/fixtures/synthetic_run/telemetry.jsonl').toString().split('\n')[0]);
const {scene} = buildObserverScene(description, pose);
const meshes = [];
scene.traverse(object => {
  if (!object.isMesh) return;
  const geometry = object.geometry;
  const count = geometry.index ? geometry.index.count : geometry.attributes.position.count;
  if (count % 3) throw new Error(`Non-triangular geometry: ${object.name}`);
  meshes.push({name: object.name || 'vehicle component', triangles: count / 3});
});
const textures = readdirSync('scene/material-swatches').filter(name => name.endsWith('.png')).sort().map(name => {
  const path = `scene/material-swatches/${name}`;
  const data = read(path);
  if (!data.subarray(0, 8).equals(Buffer.from('89504e470d0a1a0a', 'hex')) || data.toString('ascii', 12, 16) !== 'IHDR') throw new Error(`Invalid PNG: ${path}`);
  return {path, width_px: data.readUInt32BE(16), height_px: data.readUInt32BE(20), bytes: data.length};
});
const bundleDir = 'tests/fixtures/synthetic_run';
const bundle = readdirSync(bundleDir).sort().map(name => {
  const path = `${bundleDir}/${name}`;
  if (!statSync(path).isFile()) throw new Error(`Unexpected non-file: ${path}`);
  return {path, bytes: statSync(path).size};
});
const total = meshes.reduce((sum, mesh) => sum + mesh.triangles, 0);
console.log(JSON.stringify({scene_id: description.scene_id, scene_object_count: description.objects.length,
  triangle_count_all_meshes: total, triangle_target_exclusive: 500000,
  largest_mesh_triangles: Math.max(...meshes.map(mesh => mesh.triangles)),
  scene_object_triangles: meshes.filter(mesh => mesh.name !== 'vehicle component').reduce((sum, mesh) => sum + mesh.triangles, 0),
  vehicle_triangles: meshes.filter(mesh => mesh.name === 'vehicle component').reduce((sum, mesh) => sum + mesh.triangles, 0),
  textures, synthetic_fixture_files: bundle, synthetic_fixture_total_bytes: bundle.reduce((sum, file) => sum + file.bytes, 0)}, null, 2));
