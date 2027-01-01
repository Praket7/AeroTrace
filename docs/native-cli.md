# Native capture CLI

`scripts/run_native_mission.py` owns the pinned local `make px4_sitl
gz_x500_mono_cam` process group, requires an explicit calibration file and
validated run manifest, then waits for a camera frame and a PX4
`LOCAL_POSITION_NED` sample from system 1/component 1. Both adapters are local:
the MAVLink receiver binds IPv4 loopback and the camera topic must be an
absolute Gazebo topic. The lifecycle records observations with `LiveRecorder`,
closes the recorder and owned SITL, and writes `native-capture-result.json`.
The supplied calibration is validated and fingerprinted; capture does not
apply it to align clocks, move a camera frame into policy space, or send flight
commands. `capture_ready` means the two streams were observed and the recording
lifecycle closed, not that a mission ran or native acceptance was achieved.

Host invocation template, using paths configured on the host:

```sh
python3 scripts/run_native_mission.py \
  --px4-dir "$PX4_CHECKOUT" \
  --calibration "$RUN_CONFIG/camera-calibration.json" \
  --manifest "$RUN_CONFIG/run-manifest.json" \
  --output-root "$RUN_OUTPUT" \
  --camera-topic "$GAZEBO_CAMERA_TOPIC" \
  --dialect common
```

This invocation is documented, not executed as host acceptance in this work
block. Deterministic lifecycle tests use injected process, stream and recorder
fixtures; they establish cleanup and result semantics, not PX4/Gazebo behavior.
No live native acceptance evidence is claimed.
