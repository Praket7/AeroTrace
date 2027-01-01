# Observer scene viewer

The WebGL observer loads `web/public/scenes/courtyard.json`, generated from the shared courtyard description, and the first pose in `tests/fixtures/synthetic_run/telemetry.jsonl`. This is a static synthetic example, not a simulator connection or replay. The display identifies the scene version, simplified geometry and fixture pose; it is not the policy camera. A small original quadrotor uses approximate dimensions, with an amber nose in body +X. The policy-camera pane remains unavailable.

Scene positions and dimensions are metres in world ENU (+X east, +Y north, +Z up). Three.js objects retain these axes; the camera's up vector is +Z. The fixture quaternion is xyzw, mapping body FLU (+X forward, +Y left, +Z up) into world ENU. No NED conversion is implied. The implementation rejects other frame labels. The observer uses centered boxes and does not reproduce Gazebo materials, lighting, or vehicle mesh. It cannot establish sensor fidelity, flight truth, or physical validation.

Three.js [Object3D](https://threejs.org/docs/#api/en/core/Object3D) provides position and quaternion transforms; [OrbitControls](https://threejs.org/docs/#examples/en/controls/OrbitControls) provides camera navigation and [WebGLRenderer](https://threejs.org/docs/#api/en/renderers/WebGLRenderer) provides the baseline rendering path. Three.js 0.180.0 is pinned in the npm lockfile and distributed under the [MIT license](https://github.com/mrdoob/three.js/blob/r180/LICENSE).

## Evidence and limitations

2027-01-01 06:59 UTC:

- `node tests/browser/observer-scene.mjs` passed: canonical building and door positions and dimensions, fixture position and identity attitude, a 90-degree yaw, and rejection of an unsupported frame.
- `node tests/browser/panel-controls.cjs` passed.
- `node tests/browser/workstation.cjs` could not start: the Playwright Chromium executable was absent. With `CHROME_PATH` set to the installed Google Chrome, the browser exited with SIGABRT in this restricted environment. No rendered screenshot, visual inspection, or WebGL validation is claimed.

Next: run and visually inspect the viewer on a host with working WebGL and browser automation; verify the scene and vehicle at multiple viewpoints and narrow widths. Connect timestamped pose sources and validate their frame conversions before displaying recorded or live data. The wider PRD scene and replay gates remain open.
