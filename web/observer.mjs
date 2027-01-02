import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { buildObserverScene } from './observer-scene.mjs';
import { MATERIAL_PRESETS, observerPixelRatio, applyReferenceView } from './observer-quality.mjs';
import { loadPreset } from './scenario-preset.mjs';

const host = document.getElementById('observer-host');
const message = document.getElementById('observer-message');
try {
  const [sceneResponse, poseResponse, viewsResponse] = await Promise.all([
    fetch('./public/scenes/courtyard.json'), fetch('../tests/fixtures/synthetic_run/telemetry.jsonl'), fetch('../scene/manifests/courtyard.json')
  ]);
  if (!sceneResponse.ok) throw new Error('Observer scene could not be loaded');
  if (!poseResponse.ok) throw new Error('Synthetic observer fixture could not be loaded');
  if (!viewsResponse.ok) throw new Error('Authored observer views could not be loaded');
  let description = await sceneResponse.json();
  const authoring = await viewsResponse.json();
  const pose = JSON.parse((await poseResponse.text()).split('\n')[0]);
  let {scene, vehicle, sun} = buildObserverScene(description, pose);
  const renderer = new THREE.WebGLRenderer({antialias: true});
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.toneMappingExposure = description.lighting.observer.exposure;
  const quality = document.getElementById('observer-quality');
  // Original study map, deliberately limited to the courtyard surface.
  const image = new Image();
  image.src = '../scene/material-swatches/concrete-base-color.png';
  await image.decode();
  let courtyard = scene.getObjectByName('courtyard');
  let texture;
  try {
    const saved = localStorage.getItem('aerotrace-observer-material-preset');
    if (Object.hasOwn(MATERIAL_PRESETS, saved)) quality.value = saved;
  } catch {}
  sun.shadow.camera.left = -40; sun.shadow.camera.right = 40;
  sun.shadow.camera.top = 40; sun.shadow.camera.bottom = -40;
  sun.shadow.camera.near = 0.5; sun.shadow.camera.far = 150;
  scene.traverse(object => { if (object.isMesh) { object.castShadow = true; object.receiveShadow = true; } });
  function applyQuality() {
    const settings = MATERIAL_PRESETS[quality.value];
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = settings.textureSize;
    canvas.getContext('2d').drawImage(image, 0, 0, settings.textureSize, settings.textureSize);
    if (texture) texture.dispose();
    texture = new THREE.CanvasTexture(canvas);
    texture.colorSpace = THREE.SRGBColorSpace;
    courtyard.material.map = texture; courtyard.material.needsUpdate = true;
    renderer.shadowMap.enabled = settings.shadowSize > 0;
    sun.castShadow = settings.shadowSize > 0;
    if (sun.shadow.map) { sun.shadow.map.dispose(); sun.shadow.map = null; }
    if (settings.shadowSize) sun.shadow.mapSize.set(settings.shadowSize, settings.shadowSize);
    try { localStorage.setItem('aerotrace-observer-material-preset', quality.value); } catch {}
    renderer.setPixelRatio(observerPixelRatio(quality.value, window.devicePixelRatio));
    render();
  }
  const sceneChoice = document.getElementById('observer-scene-choice');
  const seedInput = document.getElementById('observer-scene-seed');
  const loadButton = document.getElementById('observer-scene-load');
  fetch('./public/scenarios/index.json').then(response => {
    if (!response.ok) throw new Error('Declared preset index unavailable');
    return response.json();
  }).then(index => {
    if (index.schema_version !== 1 || index.layout !== 'courtyard-props-v1' ||
        !Array.isArray(index.seeds) || !index.seeds.length ||
        index.seeds.some(seed => !Number.isInteger(seed) || seed < 0 || seed > 0xffffffff) ||
        new Set(index.seeds).size !== index.seeds.length) throw new Error('Invalid declared preset index');
    seedInput.replaceChildren(...index.seeds.map(seed => {
      const option = document.createElement('option'); option.value = String(seed); option.textContent = String(seed); return option;
    }));
  }).catch(error => { message.textContent = `Preset list unavailable: ${error.message}`; });
  loadButton.addEventListener('click', async () => {
    loadButton.disabled = true;
    try {
      let nextDescription, provenance;
      if (sceneChoice.value === 'default') {
        nextDescription = await (await fetch('./public/scenes/courtyard.json')).json();
        provenance = 'Default repository-generated courtyard';
      } else {
        const preset = await loadPreset(Number(seedInput.value));
        nextDescription = preset.description;
        provenance = `Preset ${preset.report.layout} · seed ${preset.report.seed} · source manifest SHA-256 ${preset.report.source_manifest_sha256} · identity SHA-256 ${preset.report.identity_sha256}`;
      }
      const next = buildObserverScene(nextDescription, pose);
      scene.clear();
      for (const child of next.scene.children.slice()) scene.add(child);
      description = nextDescription;
      vehicle = next.vehicle;
      sun = next.sun;
      courtyard = scene.getObjectByName('courtyard');
      renderer.toneMappingExposure = description.lighting.observer.exposure;
      scene.traverse(object => { if (object.isMesh) { object.castShadow = true; object.receiveShadow = true; } });
      applyQuality();
      message.textContent = `${description.scene_id} · ${provenance} · simplified observer geometry`;
    } catch (error) {
      message.textContent = `Scene not loaded: ${error.message}`;
    } finally {
      loadButton.disabled = false;
    }
  });
  host.prepend(renderer.domElement);
  const camera = new THREE.PerspectiveCamera(45, 1, .1, 200);
  camera.up.set(0,0,1);
  camera.position.set(24,-32,25);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0,0,0);
  controls.update();
  const referenceSelect = document.getElementById('observer-reference-view');
  for (const view of authoring.views) {
    const option = document.createElement('option');
    option.value = view.id;
    option.textContent = view.id.replaceAll('_', ' ');
    referenceSelect.append(option);
  }
  referenceSelect.addEventListener('change', () => {
    const view = authoring.views.find(item => item.id === referenceSelect.value);
    if (view) applyReferenceView(camera, controls, view);
    render();
  });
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
  const benchmark = document.getElementById('observer-benchmark');
  const cost = document.getElementById('observer-cost');
  quality.addEventListener('change', () => {
    applyQuality();
    cost.textContent = 'Frame cost not measured for this selection';
  });
  benchmark.addEventListener('click', async () => {
    benchmark.disabled = true;
    quality.disabled = true;
    cost.textContent = 'Measuring observer frames…';
    try {
      // finish includes completion of queued GPU work; this is a stalled wall time,
      // not normal interactive frame rate or a GPU-only timer.
      const gl = renderer.getContext();
      const samples = [];
      for (let i = 0; i < 35; i++) {
        await new Promise(resolve => requestAnimationFrame(resolve));
        gl.finish();
        const start = performance.now();
        render();
        gl.finish();
        if (i >= 5) samples.push(performance.now() - start);
      }
      samples.sort((a, b) => a - b);
      const result = {preset: quality.value, settings: MATERIAL_PRESETS[quality.value],
        timestamp_utc: new Date().toISOString(), viewport_css_px: [host.clientWidth, host.clientHeight],
        pixel_ratio: renderer.getPixelRatio(), sample_count: samples.length,
        median_ms: samples[Math.floor(samples.length / 2)], p95_ms: samples[Math.ceil(samples.length * .95) - 1],
        renderer: renderer.info.render, memory: renderer.info.memory,
        geometry: (() => {
          let meshes = 0, vertices = 0, indices = 0;
          scene.traverse(object => {
            if (!object.isMesh) return;
            meshes++;
            const position = object.geometry.attributes.position;
            vertices += position?.count ?? 0;
            indices += object.geometry.index?.count ?? 0;
          });
          return {meshes, vertices, indices};
        })(),
        transfer: performance.getEntriesByType('resource').map(entry => ({
          url: new URL(entry.name).pathname, transfer_bytes: entry.transferSize,
          decoded_body_bytes: entry.decodedBodySize
        })).filter(entry => entry.url.startsWith('/web/') || entry.url.includes('/scene/'))};
      try { localStorage.setItem('aerotrace-observer-frame-cost', JSON.stringify(result)); } catch {}
      cost.textContent = `${result.preset}: median ${result.median_ms.toFixed(2)} ms, p95 ${result.p95_ms.toFixed(2)} ms (30 stalled frames)`;
    } catch (error) {
      cost.textContent = `Frame cost unavailable: ${error.message}`;
    } finally {
      benchmark.disabled = false;
      quality.disabled = false;
    }
  });
  controls.addEventListener('change', render);
  new ResizeObserver(render).observe(host);
  applyQuality();
  message.textContent = `${description.scene_id} · default courtyard · simplified observer geometry · synthetic fixture pose [${pose.measurements.position.value.join(', ')}] m ENU`;
} catch (error) {
  message.textContent = `Observer unavailable: ${error.message}. Check the static deployment assets and reload.`;
}
