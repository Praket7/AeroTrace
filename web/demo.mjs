import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { buildObserverScene } from './observer-scene.mjs';
import { comparisonFixture } from './comparison.mjs';
import { baselineSample, validatePublicDemoBundle } from './demo-data.mjs';

const get = id => document.getElementById(id);
const time = get('demo-time'), play = get('demo-play');
let timer;
let samples = comparisonFixture.baseline.samples;
const fallbackSamples = samples;
let activeSource = 'Synthetic fallback';
let importSelection = 0;
function stopPlayback() {
  if (timer) clearInterval(timer);
  timer = undefined;
  play.textContent = 'Play';
}
function renderSample() {
  const sample = baselineSample(samples, samples[Number(time.value)]?.[0]);
  if (!sample) return;
  const [north, east, down] = sample.ned;
  get('demo-output').textContent = `${sample.timeMs} ms`;
  get('demo-position').textContent = `Baseline position: ${north}, ${east}, ${down} m local NED (north, east, down).`;
  if (vehicle) { vehicle.position.fromArray(sample.enu); draw(); }
}
let vehicle, draw = () => {};
time.addEventListener('input', renderSample);
play.addEventListener('click', () => {
  if (timer) { stopPlayback(); return; }
  if (Number(time.value) >= Number(time.max)) time.value = time.min;
  renderSample(); play.textContent = 'Pause';
  timer = setInterval(() => { if (Number(time.value) >= Number(time.max)) { clearInterval(timer); timer = undefined; play.textContent = 'Play'; return; } time.value = String(Number(time.value) + 1); renderSample(); }, 1000);
});
renderSample();
get('demo-bundle').addEventListener('change', async event => {
  const file = event.target.files?.[0]; if (!file) return;
  const selection = ++importSelection;
  stopPlayback();
  const fileLimit = 8 * 1024 * 1024;
  try {
    if (file.size > fileLimit) throw new Error('file exceeds 8 MiB local demo limit');
    const sourceText = await file.text();
    if (selection !== importSelection) return;
    if (sourceText.length > fileLimit) throw new Error('file exceeds 8 MiB local demo limit');
    const bundle = validatePublicDemoBundle(JSON.parse(sourceText));
    if (selection !== importSelection) return;
    samples = bundle.samples; time.min = '0'; time.max = String(samples.length - 1); time.step = '1'; time.value = '0';
    activeSource = `Recorded bundle ${bundle.recordingId}`;
    get('demo-output').textContent = '';
    renderSample();
    get('demo-status').textContent = `Recorded input loaded: ${bundle.recordingId} · ${bundle.license} · source ${bundle.sourceUrl} · redistribution ${bundle.redistribution}. Browser-local file; source and rights declarations are not independently authenticated.`;
    get('demo-provenance').textContent = `Recorded bundle ${bundle.recordingId}; ${bundle.samples.length} local-NED samples. Observer geometry and camera illustration below remain synthetic and are not recorded artifacts.`;
  } catch (error) {
    if (selection !== importSelection) return;
    samples = fallbackSamples; activeSource = 'Synthetic fallback';
    time.min = '0'; time.max = String(samples.length - 1); time.step = '1'; time.value = '0'; renderSample();
    get('demo-status').textContent = `Recorded bundle rejected: ${error.message}. Active data: synthetic fallback.`;
    get('demo-provenance').textContent = 'Synthetic fallback selected. Hand-authored positions are not recorded flight data.';
  }
});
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
  ctx.putImageData(pixels,0,0); renderSample();
  if (activeSource === 'Synthetic fallback') get('demo-status').textContent = 'Synthetic observer ready · no simulator connected';
} catch (error) { get('demo-status').textContent = `Demo unavailable: ${error.message}. Check deployment assets and reload.`; }
