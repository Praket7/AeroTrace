# Native calibration preparation

`scripts/prepare_native_calibration.py` validates a raw evidence record and
writes a version 1 snapshot. `scripts/capture_native_observation.py` owns a
local SITL process, subscribes to Gazebo and loopback MAVLink, and writes raw
evidence. It does not send flight commands or make a run manifest. Do not use
a hand-authored fixture as native evidence.

The evidence file must come from a locally owned `make px4_sitl gz_x500_mono_cam`
session with its unique `GZ_PARTITION`, retained stdin pipe and process-group
cleanup as implemented by `OwnedSITL`. Startup waits up to 30 seconds for an
image, a correctly typed `gz.msgs.Clock` sample, and PX4
`ATTITUDE_QUATERNION` plus `LOCAL_POSITION_NED` from MAVLink source 1/1. The
requested recording duration starts after all are present. A timeout names
the missing stream and suggests checking the topic/type, UDP port and source.
The evidence records observed Gazebo clock bounds and samples. Camera header
timestamps and the world clock have shared Gazebo simulation-clock provenance;
they are not independent measured pairs, and the recorder emits no
`clock_pairs`. PX4 boot timestamps remain unaligned. Do not pass this evidence
to clock fitting until independently measured camera-clock pairs are available.
Quaternion ordering and body-to-NED direction
follow the [MAVLink common message definition](https://mavlink.io/en/messages/common.html).
Gazebo's world clock is a `gz.msgs.Clock` stream; see the [Gazebo Sim clock
topic reference](https://gazebosim.org/api/sim/10/classgz_1_1sim_1_1Server.html).

Clock fitting requires at least five strictly increasing independent pairs, limits
rate error to 2000 ppm and maximum residual to 20 ms. The reported residual is
the measured fit bound; it does not include unobserved acquisition pairing
error. If the evidence cannot establish pairing at acquisition, it is
ambiguous and must be rejected upstream. The transform is a snapshot from one
observed PX4 attitude and position. Its origins must be described explicitly:
body origin is the PX4 vehicle body origin; local NED origin is the PX4
estimator's local origin. Translation is in metres. This transform is not
time invariant as the vehicle moves.

Keep raw evidence outside git, for example under `runs/private/`. The emitted
calibration includes the raw evidence SHA-256 and sample uncertainty. After a
native observation timeout, inspect the owned SITL log and verify the actual
Gazebo topic names/types and PX4 UDP output endpoint. Retry with those observed
topic names, using a new private output path:

```sh
PYTHONPATH=. python3 scripts/capture_native_observation.py \
  --px4-dir "$PX4_DIR" --camera-topic "$CAMERA_TOPIC" \
  --clock-topic "$CLOCK_TOPIC" --mavlink-port 14540 --dialect common \
  --duration 10 --output /path/to/private/native-observation-retry.json
```

This is preparation tooling evidence only. No native observation was captured
in this work block, and no native mission or physical flight success is claimed.

## Repair check record

`python3 -m unittest tests.test_native_observation -v` passed (5 tests), and
`python3 -m py_compile aerotrace/native_observation.py scripts/capture_native_observation.py`
plus `git diff --check` passed. The requested full command
`python3 -m unittest discover -s tests -v` ran 422 tests and did not pass in
this checkout: two asset-provenance checks lack the four declared
`node_modules/three` build inputs; three subprocess tests exit early because
their child Python cannot import `test_run_manifest`; and the two
recording-lifecycle subprocess tests have the same import failure. Run the
full suite where those build inputs and child test import paths are installed.
The live retry command above remains unverified because no running native
Gazebo/PX4 topic publishers were available in this work block.
