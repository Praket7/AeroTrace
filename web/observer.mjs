import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { buildObserverScene } from './observer-scene.mjs';
import { observerPixelRatio } from './observer-quality.mjs';

const host = document.getElementById('observer-host');
const message = document.getElementById('observer-message');
try {
  const [sceneResponse, poseResponse] = await Promise.all([
    fetch('./public/scenes/courtyard.json'), fetch('../tests/fixtures/synthetic_run/telemetry.jsonl')
  ]);
  if (!sceneResponse.ok || !poseResponse.ok) throw new Error('Scene or fixture could not be loaded');
  const description = await sceneResponse.json();
  const pose = JSON.parse((await poseResponse.text()).split('\n')[0]);
  const {scene, vehicle} = buildObserverScene(description, pose);
  const renderer = new THREE.WebGLRenderer({antialias: true});
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.toneMappingExposure = description.lighting.observer.exposure;
  const quality = document.getElementById('observer-quality');
  function applyQuality() {
    renderer.setPixelRatio(observerPixelRatio(quality.value, window.devicePixelRatio));
    render();
  }
  host.prepend(renderer.domElement);
  const camera = new THREE.PerspectiveCamera(45, 1, .1, 200);
  camera.up.set(0,0,1);
  camera.position.set(24,-32,25);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0,0,0);
  controls.update();
  const label = document.createElement('span');
  label.className = 'observer-object-label';
  label.textContent = 'Vehicle · synthetic pose';
  host.append(label);
  const point = new THREE.Vector3();
  function render() {
    const width = host.clientWidth, height = host.clientHeight;
    if (!width || !height) return;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.render(scene, camera);
    point.copy(vehicle.position).add(new THREE.Vector3(0,0,.5)).project(camera);
    label.hidden = point.z < -1 || point.z > 1 || Math.abs(point.x) > 1 || Math.abs(point.y) > 1;
    label.style.left = `${(point.x + 1) * 50}%`;
    label.style.top = `${(1 - point.y) * 50}%`;
  }
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  let down;
  renderer.domElement.addEventListener('pointerdown', event => { down = [event.clientX, event.clientY]; });
  renderer.domElement.addEventListener('pointerup', event => {
    if (!down || Math.hypot(event.clientX - down[0], event.clientY - down[1]) > 4) return;
    const rect = renderer.domElement.getBoundingClientRect();
    pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
    raycaster.setFromCamera(pointer, camera);
    const hit = raycaster.intersectObjects(scene.children, false).find(item => description.objects.some(object => object.id === item.object.name));
    if (hit) window.dispatchEvent(new CustomEvent('scene-pick', {detail: {id: hit.object.name}}));
  });
  window.addEventListener('scene-selection', event => {
    for (const object of description.objects) {
      const mesh = scene.getObjectByName(object.id);
      mesh.material.emissive.setHex(object.id === event.detail.id ? 0x22636a : 0x000000);
    }
    render();
  });
  quality.addEventListener('change', applyQuality);
  controls.addEventListener('change', render);
  new ResizeObserver(render).observe(host);
  applyQuality();
  message.textContent = `${description.scene_id} · simplified observer geometry · synthetic fixture pose [${pose.measurements.position.value.join(', ')}] m ENU`;
} catch (error) {
  message.textContent = `Observer unavailable: ${error.message}. Serve the repository root and install dependencies.`;
}
