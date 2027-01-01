import * as THREE from 'three';

// Scene and body coordinates are both right-handed, Z-up; no axis swap is needed.
export function buildObserverScene(description, pose) {
  if (description.frame !== 'right-handed: +X east, +Y north, +Z up' ||
      pose.frame !== 'world_ENU' || pose.body_frame !== 'body_FLU') throw new Error('Unsupported coordinate frame');
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x303a3d);
  for (const object of description.objects) {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(...object.size_m),
      new THREE.MeshStandardMaterial({color: new THREE.Color(...object.color.slice(0, 3)), roughness: 0.9}));
    mesh.name = object.id;
    mesh.position.fromArray(object.center_m);
    scene.add(mesh);
  }
  const vehicle = new THREE.Group();
  vehicle.name = 'synthetic_vehicle';
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.22, 0.1), new THREE.MeshStandardMaterial({color: 0x152326}));
  vehicle.add(body);
  for (const [x,y] of [[.174,.174],[.174,-.174],[-.174,.174],[-.174,-.174]]) {
    const rotor = new THREE.Mesh(new THREE.CylinderGeometry(.12,.12,.01,24), new THREE.MeshStandardMaterial({color: 0x85cdd4}));
    rotor.rotation.x = Math.PI / 2;
    rotor.position.set(x,y,.06);
    vehicle.add(rotor);
  }
  const nose = new THREE.Mesh(new THREE.BoxGeometry(.12,.08,.06), new THREE.MeshStandardMaterial({color: 0xf0b65c}));
  nose.position.x = .22;
  vehicle.add(nose);
  vehicle.position.fromArray(pose.measurements.position.value);
  vehicle.quaternion.fromArray(pose.measurements.orientation.value).normalize();
  scene.add(vehicle);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x55605a, description.lighting.observer.ambient_intensity));
  const sun = new THREE.DirectionalLight(0xffffff, description.lighting.observer.sun_intensity);
  sun.position.fromArray(description.lighting.direction_world_enu).multiplyScalar(-25);
  scene.add(sun);
  return {scene, vehicle, sun};
}
