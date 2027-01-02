# Developer architecture guide

This guide describes the current implementation boundary for the first-release
data path. The target flow in PRD §35 is simulator → policy → recorder →
browser, but that path is not yet connected end to end. The useful implemented
slice is native observation capture → durable recorder and a separate,
read-only browser status view.

## Current native observation path

```text
Gazebo image topic ──> CameraStream ─┐
                                     ├─> NativeCaptureSession ──> LiveRecorder
PX4 MAVLink position ─> receiver ────┘              │
                                                    └─> NativeWorkstation
                                                          └─> GET /api/native
                                                              └─> native-workstation.mjs
```

Run `scripts/record_native_streams.py` with a caller-provided manifest, camera
topic, MAVLink dialect and port. `CameraStream` supplies image bytes and source
metadata; `MavlinkTelemetryReceiver` supplies `LOCAL_POSITION_NED` observations.
`NativeCaptureSession.poll()` forwards each received item to `LiveRecorder` and
keeps the latest values for the browser snapshot. Camera and telemetry have
separate host-monotonic receive-age states (`waiting`, `live`, `stale`, or
`disconnected`). The source clocks and UTC arrival timestamps are retained,
but no shared simulation clock or coordinate transform is inferred.

`LiveRecorder` uses a bounded queue and persists camera payloads and metadata,
telemetry records, and (when a caller submits them) policy request/response
events. Queue overflow is counted. This is a durable sink, not an implicit
policy runner. The current native command calls only `record_camera` and
`record_telemetry`.

`NativeWorkstation` serves the files in `web/` and a loopback-only, read-only
`GET /api/native` snapshot. The browser polls that endpoint every 500 ms and
shows the latest native image and position, their source clocks, freshness and
whether the recorder accepted each sample. The request can omit an unchanged
camera payload using `after_camera_generation`. This endpoint is transient
status: it does not stream recorded files or drive the browser's replay
timeline. Separately, the workstation supports a local folder import of a
verified native replay export. Its camera frames follow timeline seeks, while
telemetry and the position plot are still unavailable or fixture-backed; see
[native browser replay](native-browser-replay.md).

## Policy and browser boundaries

`aerotrace/policy_camera.py` contains a tested image conversion seam. It packs
mono8, rgb8 or bgr8 captures into the policy adapter's rgb8 request, preserves
capture lineage and requires imported calibration plus a caller-supplied
mapped simulation timestamp. `aerotrace/policy_adapter.py` validates the
request/response contract and bounds velocity output. `aerotrace/policy_process.py`
provides a local policy lifecycle wrapper. These pieces are not invoked by
`record_native_streams.py`: the native session exposes
`policy_input_verified: false`, the workstation snapshot says policy input is
unavailable, and the browser marks policy input unverified. There is no
connected native clock mapping, calibrated policy delivery, policy output to
PX4 setpoint path, or end-to-end run containing exact delivered-frame IDs and
actions. Do not describe the current native observation page as live policy
execution.

The general workstation page also contains fixture-backed preview and replay
views. They consume synthetic data packaged in the repository and are distinct
from the `/api/native` polling path. The native camera display is an observer
of the captured Gazebo message; it is not proof that those bytes reached a
policy. Browser replay of a captured native run or recorder export is not
connected by this path.

## Example invocation

The command shape below is implemented in `scripts/record_native_streams.py`;
the paths and topic must be replaced with values from an actual setup:

```sh
python scripts/record_native_streams.py \
  --manifest /path/to/observed-manifest.json \
  --output-root /path/to/runs \
  --camera-topic /world/service-yard/model/x500_mono_cam_0/link/camera_link/sensor/imager/image \
  --dialect common --mavlink-port 14555 --duration 20
```

It prints the workstation URL and reports policy input as unavailable. The
manifest is caller supplied, so its declarations must match the actual run.
The example does not establish that PX4/Gazebo is running or that messages
arrived.

## Evidence and limits

The native capture, recorder lifecycle, and workstation endpoint are covered
with constructed frames, telemetry samples and loopback HTTP tests. Policy
camera and process contracts have separate unit coverage. These tests establish
component behavior, not integration among simulator, policy, recorder and
browser. The latest readiness evidence records no usable native camera or PX4
position samples in the bounded transport probe and no connected policy-input
path. P0-03, P0-04 and P0-05 therefore remain open for real stream and mission
evidence; P0-06 remains open for synchronized recorded-run browser replay.

Relevant implementation and acceptance references: `aerotrace/native_capture.py`,
`aerotrace/native_workstation.py`, `aerotrace/live_recorder.py`,
`aerotrace/policy_camera.py`, `aerotrace/policy_adapter.py`,
`scripts/record_native_streams.py`, [native capture](native-capture.md),
[policy camera adapter](policy-camera-adapter.md), [release readiness](release-readiness.md).

Technical references for the standard-library mechanisms used by the
implementation: Python [`queue.Queue`](https://docs.python.org/3/library/queue.html)
and [`http.server`](https://docs.python.org/3/library/http.server.html).
