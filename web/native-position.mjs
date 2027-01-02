import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';

export function nedToThree(position) {
  if (!Array.isArray(position) || position.length !== 3 || !position.every(Number.isFinite)) return null;
  const [north, east, down] = position;
  return [east, north, -down];
}

export function appendTrail(trail, position, limit = 240) {
  const point = nedToThree(position);
  if (!point) return trail;
  const next = [...trail, point];
  return next.length > limit ? next.slice(next.length - limit) : next;
}

export function registeredWorldPosition(positionNed, registration) {
  const transform = registration?.transform;
  if (!Array.isArray(positionNed) || positionNed.length !== 3 || !positionNed.every(Number.isFinite) ||
      registration?.status !== 'valid' || transform?.source_frame !== 'world_enu' || transform?.target_frame !== 'local_ned' ||
      !Array.isArray(transform.rotation_ned_from_enu) || transform.rotation_ned_from_enu.length !== 3 ||
      transform.rotation_ned_from_enu.some(row => !Array.isArray(row) || row.length !== 3 || !row.every(Number.isFinite)) ||
      !Array.isArray(transform.translation_ned_m) || transform.translation_ned_m.length !== 3 || !transform.translation_ned_m.every(Number.isFinite) ||
      typeof transform.world_origin_id !== 'string' || !transform.world_origin_id.trim() ||
      typeof transform.px4_origin_id !== 'string' || !transform.px4_origin_id.trim()) return null;
  const shifted = positionNed.map((value, i) => value - transform.translation_ned_m[i]);
  const enu = [0, 1, 2].map(column => transform.rotation_ned_from_enu.reduce((sum, row, i) => sum + row[column] * shifted[i], 0));
  return enu.every(Number.isFinite) ? enu : null;
}

export function createPositionView(canvas, wrap) {
  const scene = new THREE.Scene(); scene.background = new THREE.Color('#101416');
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 1000); camera.up.set(0, 0, 1); camera.position.set(10, -10, 8);
  const renderer = new THREE.WebGLRenderer({canvas, antialias: true, alpha: false}); renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  const controls = new OrbitControls(camera, canvas); controls.target.set(0, 0, 0); controls.enableDamping = !matchMedia('(prefers-reduced-motion: reduce)').matches;
  const gridPoints = [];
  for (let i = -10; i <= 10; i++) { gridPoints.push(new THREE.Vector3(i, -10, 0), new THREE.Vector3(i, 10, 0), new THREE.Vector3(-10, i, 0), new THREE.Vector3(10, i, 0)); }
  const grid = new THREE.BufferGeometry().setFromPoints(gridPoints); scene.add(new THREE.LineSegments(grid, new THREE.LineBasicMaterial({color: 0x303a3d})));
  const axes = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0,0,0),new THREE.Vector3(3,0,0),new THREE.Vector3(0,0,0),new THREE.Vector3(0,3,0),new THREE.Vector3(0,0,0),new THREE.Vector3(0,0,3)]);
  scene.add(new THREE.LineSegments(axes, new THREE.LineBasicMaterial({color: 0x9ce7ec})));
  const origin = new THREE.Mesh(new THREE.SphereGeometry(.09, 12, 8), new THREE.MeshBasicMaterial({color: 0xffffff})); scene.add(origin);
  const marker = new THREE.Mesh(new THREE.SphereGeometry(.18, 18, 12), new THREE.MeshStandardMaterial({color: 0x43d5e2, emissive: 0x12434a})); scene.add(marker); marker.visible = false;
  const lineGeometry = new THREE.BufferGeometry(), line = new THREE.Line(lineGeometry, new THREE.LineBasicMaterial({color: 0x50dce6})); scene.add(line);
  const resize = () => { const rect = wrap.getBoundingClientRect(); if (!rect.width || !rect.height) return; renderer.setSize(rect.width, rect.height, false); camera.aspect = rect.width / rect.height; camera.updateProjectionMatrix(); };
  const observer = new ResizeObserver(resize); observer.observe(wrap); resize();
  let active = false, raf = 0, trail = [];
  const render = () => { if (!active) return; controls.update(); renderer.render(scene, camera); raf = requestAnimationFrame(render); };
  function setActive(show) { active = show; if (show) { resize(); if (!raf) render(); } else { cancelAnimationFrame(raf); raf = 0; } }
  function update(position, state = 'unavailable') {
    if (!position) { marker.visible = false; trail = []; lineGeometry.setFromPoints([]); textStatus(`PX4 telemetry ${state} · marker cleared`); return; }
    const point = nedToThree(position); if (!point) return;
    trail = appendTrail(trail, position); marker.position.set(...point); marker.visible = true;
    lineGeometry.setFromPoints(trail.map(p => new THREE.Vector3(...p))); lineGeometry.computeBoundingSphere();
    textStatus(`Live · N ${position[0].toFixed(2)} m · E ${position[1].toFixed(2)} m · D ${position[2].toFixed(2)} m`);
  }
  function updateRegistered(positionNed, registration) {
    const transform = registration?.transform, enu = registeredWorldPosition(positionNed, registration);
    if (!enu) { update(null, 'registration unavailable'); return; }
    trail = [...trail, enu]; if (trail.length > 240) trail = trail.slice(-240);
    marker.position.set(...enu); marker.visible = true;
    lineGeometry.setFromPoints(trail.map(p => new THREE.Vector3(...p))); lineGeometry.computeBoundingSphere();
    textStatus(`Registered world ENU · E ${enu[0].toFixed(2)} m · N ${enu[1].toFixed(2)} m · Up ${enu[2].toFixed(2)} m · ${transform.world_origin_id} → ${transform.px4_origin_id}`);
  }
  function textStatus(value) { const message = wrap.querySelector('#native-position-message'); if (message) message.textContent = value; }
  return {setActive, update, updateRegistered, destroy() { setActive(false); observer.disconnect(); controls.dispose(); renderer.dispose(); }};
}
