# Native calibration preparation

`scripts/prepare_native_calibration.py` validates a raw evidence record and
writes a version 1 snapshot for the read-only native setup. It does not launch
SITL, collect evidence itself, make a run manifest, or send flight commands.
That capture/manifest integration remains the next required increment. Do not
use a hand-authored fixture as native evidence.

The evidence file must come from a locally owned `make px4_sitl gz_x500_mono_cam`
session with its unique `GZ_PARTITION`, retained stdin pipe and process-group
cleanup as implemented by `OwnedSITL`. It must contain camera timestamp pairs
measured against actual `/world/<name>/clock` simulation time, not UTC or
arrival timestamps; and the latest PX4 `ATTITUDE_QUATERNION` and
`LOCAL_POSITION_NED` samples. Quaternion ordering and body-to-NED direction
follow the [MAVLink common message definition](https://mavlink.io/en/messages/common.html).
Gazebo's world clock is a `gz.msgs.Clock` stream; see the [Gazebo Sim clock
topic reference](https://gazebosim.org/api/sim/10/classgz_1_1sim_1_1Server.html).

Clock fitting requires at least five strictly increasing observations, limits
rate error to 2000 ppm and maximum residual to 20 ms. The reported residual is
the measured fit bound; it does not include unobserved acquisition pairing
error. If the evidence cannot establish pairing at acquisition, it is
ambiguous and must be rejected upstream. The transform is a snapshot from one
observed PX4 attitude and position. Its origins must be described explicitly:
body origin is the PX4 vehicle body origin; local NED origin is the PX4
estimator's local origin. Translation is in metres. This transform is not
time invariant as the vehicle moves.

Keep raw evidence outside git, for example under `runs/private/`. The emitted
calibration includes the raw evidence SHA-256 and sample uncertainty. Example
host invocation after a native observation recorder produces valid evidence:

```sh
PYTHONPATH=. python3 scripts/prepare_native_calibration.py \
  /path/to/private/native-observation.json \
  --output /path/to/private/native-calibration-v1.json \
  --body-origin 'PX4 vehicle body origin' \
  --ned-origin 'PX4 local NED estimator origin'
```

This is preparation tooling evidence only. No native observation was captured
in this work block, and no native mission or physical flight success is claimed.
