# Native stream capture

`scripts/record_native_streams.py` joins the existing Gazebo image and MAVLink
`LOCAL_POSITION_NED` receivers to `LiveRecorder`. Supply an observed run
manifest, the absolute Gazebo image topic, explicit pymavlink dialect and an
output directory. The command writes source-preserving camera artifacts and
telemetry events into the same run directory. It prints independent
`waiting`, `live`, `stale`, or `disconnected` stream states and recorder queue
drops. The threshold is host-monotonic receive age in seconds; it is not a
camera-to-telemetry synchronization measurement.

The recorder also serves the browser workstation from the validated
`dist/public` build and a read-only `GET /api/native` snapshot on IPv4
loopback. The default port is 8765;
`--http-port 0` selects an available port. The command prints the URL. The
snapshot carries the latest captured image, latest MAVLink local-position
sample, independent receive-age states, source clocks and UTC arrival times.
It is transient live status; the durable run remains in `LiveRecorder`. Camera
and telemetry snapshots also expose whether the recorder queue accepted that
latest item, so an observed but dropped sample is not labeled recorded.

Example, after a native PX4/Gazebo session advertises the configured streams:

```sh
python scripts/record_native_streams.py \
  --manifest /path/to/observed-manifest.json \
  --output-root /path/to/runs \
  --camera-topic /world/service-yard/model/x500_mono_cam_0/link/camera_link/sensor/imager/image \
  --dialect common --mavlink-port 14550 --duration 20
```

Manifest fields remain caller supplied and must describe the actual PX4,
Gazebo, scene, policy declaration, versions, settings and clock domains. Camera
header time is labeled unverified by the adapter; MAVLink boot milliseconds
remain unaligned. The session does not derive a Gazebo-world-to-PX4-local-NED
transform, fit a clock bridge, or claim that any captured frame reached a
policy. These require identified native calibration pairs and a policy runner
that records the exact delivered frame ID. The browser shows the native camera
separately from the external observer and keeps the policy camera unavailable.
Native NED values are shown with their declared frame and units; no simulation
clock is inferred from either source clock.

## Live workstation startup

From the repository root, after installing the project's Python dependencies
and preparing an observed run manifest, build the public assets and start the
native read-only capture server:

```sh
npm ci
npm run build
python scripts/record_native_streams.py \
  --manifest /absolute/path/to/observed-manifest.json \
  --output-root /absolute/path/to/runs \
  --camera-topic /world/service-yard/model/x500_mono_cam_0/link/camera_link/sensor/imager/image \
  --dialect common --mavlink-port 14550 --http-port 8765
```

Open the exact loopback URL printed by the command, normally
`http://127.0.0.1:8765/`. That server explicitly rewrites the workstation
module URL to enable native polling; the static public build at
`/web/index.html` does not poll `/api/native`. The main stage then displays
the Gazebo image directly and the live inspector reports PX4 `LOCAL_POSITION_NED`
position and velocity in metres and metres per second. The rolling list uses
browser receive UTC time, not a synchronized simulation timeline. A
`Show synthetic preview` switch exposes the separate authored preview and is
labelled as synthetic. No attitude, AGL, policy input, confidence, camera to
telemetry clock mapping, or world to local NED calibration is inferred.

Camera snapshots may omit the `camera` key when
`after_camera_generation` matches the current generation. Clients keep the
last image in that case. Camera and telemetry freshness are independent and
use host monotonic receive ages. The browser accepts only bounded `mono8`,
`rgb8`, and `bgr8` payloads with a sufficient row stride; malformed frames
are discarded. The endpoint is read-only and loopback-only.

## Native evidence and limitation

The task supplied PX4 v1.16.0 checkout and local build logs were inspected.
The latest `px4-build-final.log` reaches PX4 C++ compilation and fails in
`platforms/posix/src/px4/common/px4_daemon/pxh.cpp:104` because a variable
length array is treated as a Clang C++ extension and warnings are errors
(`-Werror=vla-cxx-extension`). The earlier native mission record also reports
that the bounded `make px4_sitl gz_x500_mono_cam` attempt exited before PX4 or
Gazebo startup due host permission errors. No current native camera or
telemetry samples, clock pairs, or coordinate calibration are available.
Therefore this is an adapter-to-recorder integration seam with constructed
fixture coverage, not live native acceptance. The user-supplied local setup
notes specify activating the adjacent venv and setting
`CMAKE_PREFIX_PATH=/opt/homebrew/opt/qt@5`; those settings do not address the
observed PX4 source compile failure. Do not report live workstation or policy
input integration until a bounded native run produces inspectable evidence.

Latest bounded transport probe, 2027-01-01 17:34 UTC, run with
`PYTHONPATH=. python3 scripts/native_transport_smoke.py --duration 1`: no camera
frame or PX4 `LOCAL_POSITION_NED` sample arrived; the Gazebo pose read timed
out. Receiver counters were all zero. This establishes only that the attempted
probe did not observe a stream in that window, not that a stream is globally
unavailable.

## Focused checks

`PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests python3 -m unittest -v
tests.test_native_capture tests.test_gazebo_camera tests.test_telemetry
tests.test_recording_lifecycle`
checks forwarding, native snapshot provenance, loopback HTTP serving,
missing/stale/disconnected states, source adapters and durable recording.
Adapter and lifecycle coverage includes constructed fixtures and loopback
MAVLink packets; it does not establish Gazebo/PX4 native runtime behavior.
`node --check web/native-workstation.mjs` checks browser module syntax.
`node tests/browser/native-workstation.mjs` checks constructed RGB conversion,
clock labels and unmapped telemetry display. Endpoint and snapshot tests use
constructed data and do not establish native runtime or rendered browser
behavior. The loopback server uses Python's
[`http.server`](https://docs.python.org/3/library/http.server.html) module.

Primary interface references: [Gazebo Sim topic transport](https://gazebosim.org/api/transport/),
[PX4 v1.16 Gazebo simulation](https://docs.px4.io/v1.16/en/sim_gazebo_gz/),
and the [MAVLink LOCAL_POSITION_NED message](https://mavlink.io/en/messages/common.html#LOCAL_POSITION_NED).
