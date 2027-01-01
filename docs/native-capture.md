# Native stream capture

`scripts/record_native_streams.py` joins the existing Gazebo image and MAVLink
`LOCAL_POSITION_NED` receivers to `LiveRecorder`. Supply an observed run
manifest, the absolute Gazebo image topic, explicit pymavlink dialect and an
output directory. The command writes source-preserving camera artifacts and
telemetry events into the same run directory. It prints independent
`waiting`, `live`, `stale`, or `disconnected` stream states and recorder queue
drops. The threshold is host-monotonic receive age in seconds; it is not a
camera-to-telemetry synchronization measurement.

Example, after a native PX4/Gazebo session advertises the configured streams:

```sh
python scripts/record_native_streams.py \
  --manifest /path/to/observed-manifest.json \
  --output-root /path/to/runs \
  --camera-topic /world/service-yard/model/x500_mono_cam_0/link/camera_link/sensor/imager/image \
  --dialect common --mavlink-port 14555 --duration 20
```

Manifest fields remain caller supplied and must describe the actual PX4,
Gazebo, scene, policy declaration, versions, settings and clock domains. Camera
header time is labeled unverified by the adapter; MAVLink boot milliseconds
remain unaligned. The session does not derive a Gazebo-world-to-PX4-local-NED
transform, fit a clock bridge, or claim that any captured frame reached a
policy. These require identified native calibration pairs and a policy runner
that records the exact delivered frame ID. The JSON state is currently a CLI
status report; the existing browser workstation is still a fixture preview and
does not subscribe to this recorder.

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

## Focused checks

`PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests python3 -m unittest -v
tests.test_native_capture tests.test_gazebo_camera tests.test_telemetry
tests.test_recording_lifecycle`
checks forwarding, missing/stale/disconnected states, source adapters and
durable recording. Adapter and lifecycle coverage includes constructed
fixtures and loopback MAVLink packets; it does not establish Gazebo/PX4 native
runtime behavior.

Primary interface references: [Gazebo Sim topic transport](https://gazebosim.org/api/transport/),
[PX4 v1.16 Gazebo simulation](https://docs.px4.io/v1.16/en/sim_gazebo_gz/),
and the [MAVLink LOCAL_POSITION_NED message](https://mavlink.io/en/messages/common.html#LOCAL_POSITION_NED).
