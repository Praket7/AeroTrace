# Native transport evidence (NATIVE-005)

## What the local stream reports establish

The reports in the adjacent private native workspace are dated 2027-01-01. They are evidence from that local run and are not committed here. `streams-20270101T172405Z/report.json` records a publisher of `gz.msgs.Image` at `/world/default/model/x500_mono_cam_0/link/camera_link/sensor/imager/image`, sample size 14,745,857 bytes, and MAVLink `HEARTBEAT`, `ATTITUDE`, `LOCAL_POSITION_NED`, and `GLOBAL_POSITION_INT`. The accompanying image sample has dimensions 1280×960, `RGB_INT8`, frame ID `x500_mono_cam_0::camera_link::imager`, and Gazebo header time 7.268 seconds. The report's observed `LOCAL_POSITION_NED` has `time_boot_ms=5716`. Its discovery list also includes `/world/default/dynamic_pose/info` as `gz.msgs.Pose_V`; the accompanied sample was 57 bytes and header-only. It is not a usable position observation. PX4 `LOCAL_POSITION_NED` is the available position source.

The report's MAVLink `LOCAL_POSITION_NED.time_boot_ms` and Gazebo image header timestamp are retained as separate source clocks. No paired clock anchors, uncertainty estimate, coordinate transform, or policy-delivery measurement is present. PX4 defines this message's position in metres and velocity in metres per second in local NED, with `time_boot_ms` measured since boot ([MAVLink common message definition](https://mavlink.io/en/messages/common.html#LOCAL_POSITION_NED)). Gazebo's image message carries its own header ([Gazebo `Image` message definition](https://github.com/gazebosim/gz-msgs/blob/gz-msgs10/proto/gz/msgs/image.proto)); the adapter labels its timestamp unverified and unaligned.

The files `camera.pbtxt`, `pose.pbtxt`, and `launch.log` are private native evidence. They are intentionally not copied to this repository. `fixtures/native-observed-schemas.json` contains only a small sanitized schema fixture: reported image dimensions and identifiers, the observed header-only pose condition, and a rounded MAVLink sample. It is not a full payload or a new live capture.

## Adapter and smoke flow

`aerotrace.gazebo_camera.CameraStream` checks the discovered publisher type and receives JSON image messages, validating dimensions, encoding, bytes and the Gazebo source timestamp. `aerotrace.telemetry.MavlinkTelemetryReceiver` binds to loopback and maps only MAVLink 2 `LOCAL_POSITION_NED`, retaining packet source IDs, boot milliseconds, NED metres and velocity in metres per second. `aerotrace.gazebo_pose.read_once` accepts only `gz.msgs.Pose_V` and requires a populated named pose, finite position and a unit quaternion. Thus the observed 57-byte header-only sample returns unavailable instead of fabricating vehicle pose. The smoke command probes all three streams and emits metadata only.

With the local SITL already running and configured to emit its normal MAVLink 2
GCS stream to loopback UDP port 14550, run:

```sh
PYTHONPATH=. python3 scripts/native_transport_smoke.py --duration 10
```

The bounded command prints a JSON observation report and exits 0 only if it receives an image and a selected-source local position before the deadline. It sends no flight commands, saves no image bytes and does not alter message rates. Override the camera topic, MAVLink port, source system or duration for a different observed setup. A missing stream is reported as unavailable with exit 2. `gz` and `pymavlink` must be available in the invoking environment. Start the SITL using the compatibility instructions; do not present the smoke report as policy input or a mission run.

## Verification and limits

Focused checks:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_gazebo_pose tests.test_gazebo_camera tests.test_telemetry
PYTHONPATH=. python3 scripts/native_transport_smoke.py --duration 0.1
```

The unit tests exercise sanitized fixture and malformed-input behavior. In this checkout, the 0.1-second smoke invocation exited 2 with no camera frame, no local-position datagram, and a `Pose_V` probe timeout; no live stream was available. That result is distinct from the supplied earlier native report. This smoke path does not align clocks, map NED to Gazebo world, persist raw samples, inspect camera quality, measure camera-to-policy delivery, or validate physical flight. For camera acquisition and timing, Gazebo's transport CLI supports topic type inspection and message echo; this implementation uses those documented local CLI surfaces ([Gazebo Transport topic tools](https://gazebosim.org/api/transport/14/gz_topic.html)).
