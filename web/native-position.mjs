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
  function textStatus(value) { const message = wrap.querySelector('#native-position-message'); if (message) message.textContent = value; }
  return {setActive, update, destroy() { setActive(false); observer.disconnect(); controls.dispose(); renderer.dispose(); }};
}
