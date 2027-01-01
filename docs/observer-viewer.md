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

## Observer quality and profiling

The observer quality selector defaults to Standard, which caps the renderer pixel ratio at 2; Low caps it at 1 (or the device ratio if lower). At a device ratio of 2, Low requests one quarter as many backing-store pixels as Standard for the same CSS size. Three.js documents [setPixelRatio](https://threejs.org/docs/#api/en/renderers/WebGLRenderer.setPixelRatio) and [setSize](https://threejs.org/docs/#api/en/renderers/WebGLRenderer.setSize); the browser's [devicePixelRatio](https://developer.mozilla.org/en-US/docs/Web/API/Window/devicePixelRatio) relates CSS and physical pixels. The scene has no textures or enabled shadows to reduce, so this preset changes resolution only; geometry and the policy camera are unaffected. This is a cost reduction, not a measured speedup. The observer renders on changes, not continuously; idle render frequency is not a meaningful throughput measurement.

2027-01-01 07:16 UTC profiling attempt: MacBook Air (Mac16,12), Apple M4 with 10 CPU cores and 10 GPU cores, 24 GB memory, macOS 27.3.1 (26C91), Three.js 0.180.0, scene SHA-256 `7409f03b7799a038441e22b8cde29ed76eb980e9cc5c8e2e5fd2709283a79a87`. `npm ci --cache /tmp/aerotrace-at041-npm-cache` succeeded; `node tests/browser/observer-quality.mjs` and `node tests/browser/observer-scene.mjs` passed. `CHROME_PATH='<installed Google Chrome executable>' node tests/browser/workstation.cjs` failed before page load: Chrome exited with SIGABRT and Playwright reported EPERM while attempting cleanup. Neither 1440 × 900 nor 390 × 844 CSS viewport was rendered; measured frame rates, frame-time percentiles and GPU timings are unavailable. The 30 frames/s target is unverified. These are synthetic observer-only conditions, not a live sensor or combined simulator profile.

Next: run on a browser-capable host at both documented viewport sizes and each preset, recording browser version, effective device ratio, canvas backing dimensions, and scene hash. Use a repeatable continuous camera orbit workload for a fixed interval after warm-up; report rendered frames per elapsed second and median and 95th-percentile frame intervals, including display refresh and background throttling conditions. Separately measure CPU and GPU times where supported and profile sensor-only and combined loads when those exist. Check visual quality, responsive layout and keyboard accessibility in the rendered browser. Do not infer simulation real-time factor from observer throughput.
