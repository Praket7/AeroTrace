import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { buildObserverScene } from './observer-scene.mjs';
import { comparisonFixture } from './comparison.mjs';
import { baselineSample } from './demo-data.mjs';

const get = id => document.getElementById(id);
const time = get('demo-time'), play = get('demo-play');
let timer;
function renderSample() {
  const sample = baselineSample(comparisonFixture.baseline.samples, Number(time.value));
  if (!sample) return;
  const [north, east, down] = sample.ned;
  get('demo-output').textContent = `${sample.timeMs / 1000} s / 3 s`;
  get('demo-position').textContent = `Baseline position: ${north}, ${east}, ${down} m local NED (north, east, down).`;
  if (vehicle) { vehicle.position.fromArray(sample.enu); draw(); }
}
let vehicle, draw = () => {};
time.addEventListener('input', renderSample);
play.addEventListener('click', () => {
  if (timer) { clearInterval(timer); timer = undefined; play.textContent = 'Play'; return; }
  if (Number(time.value) === 3000) time.value = '0';
  renderSample(); play.textContent = 'Pause';
  timer = setInterval(() => { time.value = String(Number(time.value) + 1000); renderSample(); if (Number(time.value) >= 3000) { clearInterval(timer); timer = undefined; play.textContent = 'Play'; } }, 1000);
});
renderSample();
try {
  const [sceneResponse, cameraResponse] = await Promise.all([fetch('./public/scenes/courtyard.json'), fetch('../fixtures/policy-camera-delivered.json')]);
  if (!sceneResponse.ok || !cameraResponse.ok) throw Error('scene or image fixture unavailable');
  const description = await sceneResponse.json(), image = await cameraResponse.json();
  const pose = {frame:'world_ENU', body_frame:'body_FLU', measurements:{position:{value:[0,0,3]}, orientation:{value:[0,0,0,1]}}};
  const built = buildObserverScene(description, pose); vehicle = built.vehicle;
  const host = get('demo-view'), renderer = new THREE.WebGLRenderer({antialias:true});
  host.append(renderer.domElement);
  const camera = new THREE.PerspectiveCamera(45, 1, .1, 200); camera.up.set(0,0,1); camera.position.set(24,-32,25);
  const controls = new OrbitControls(camera, renderer.domElement); controls.target.set(0,0,0); controls.update();
  draw = () => { const w = host.clientWidth, h = host.clientHeight; if (!w || !h) return; renderer.setSize(w,h,false); camera.aspect=w/h; camera.updateProjectionMatrix(); renderer.render(built.scene,camera); };
  controls.addEventListener('change', draw); new ResizeObserver(draw).observe(host);
  const ctx = get('demo-camera').getContext('2d'), pixels = ctx.createImageData(4,3);
  for (let i=0;i<12;i++) pixels.data.set([...image.frame.rgb.slice(i*3,i*3+3),255],i*4);
  ctx.putImageData(pixels,0,0); renderSample(); get('demo-status').textContent = 'Synthetic observer ready · no simulator connected';
} catch (error) { get('demo-status').textContent = `Demo unavailable: ${error.message}. Check deployment assets and reload.`; }
