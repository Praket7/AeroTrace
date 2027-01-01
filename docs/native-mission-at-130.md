# First native mission attempt (AT-130)

## Attempt and outcome

At 2027-01-01 16:04 UTC, the bounded attempt used the pinned profile in
[`environment.json`](../environment.json), the commands in
[`compatibility.md`](compatibility.md#launch-and-smoke-evidence), and the
documented local checkout path `/Users/pcg/src/PX4-Autopilot`:

```sh
python3 scripts/preflight.py --px4-dir /Users/pcg/src/PX4-Autopilot
python3 scripts/sitl_supervisor.py --px4-dir /Users/pcg/src/PX4-Autopilot \
  --startup-timeout 30 --log "$TMPDIR/aerotrace-sitl/camera-sitl.log"
```

Observed inventory: CPython 3.10.18; macOS 27.3.1 arm64; `gz-sim` 8.16.0;
Git 2.55.0; GNU Make 3.81; CMake 4.5.1; Apple clang 21.0.0; Ninja unavailable.
The PX4 path had no checkout/Makefile. Preflight therefore failed the pinned
host profile, Ninja tool check and PX4 checkout check. The supervisor rejected
the missing Makefile before starting a child process. No build, Gazebo launch,
camera/odometry messages, mission, or log file was produced. This is an
actionable environment blocker, not a failed flight. P0-01 and P0-04 remain
open.

The diagnostic now stops at a missing PX4 Makefile with a specific blocker,
instead of issuing follow-up Git commands against a nonexistent path. For a
clean PX4 v1.16.0 install, preflight recommends explicitly installing
`px4-sim` before running the tagged setup helper because the helper may skip
that formula when it is absent. The pinned [PX4 v1.16.0 macOS setup
script](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/Tools/setup/macos.sh)
is the primary source for that branch behavior. Supported-host details and
install commands are in [compatibility](compatibility.md#clean-setup).

## Focused verification

At 2027-01-01 16:05 UTC,
`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_preflight
tests.test_sitl_supervisor` passed 16 tests. Tests cover fixture labeling,
missing PX4 path diagnostics, mocked tool inventory and fake-process
supervision; they do not establish native launch behavior. P0-01 still needs
a supported macOS 15 arm64 host, the exact pinned PX4 checkout and initialized
submodules, then captured process logs and actual camera and telemetry samples.

## Primary references

- [PX4 v1.16 macOS development setup](https://docs.px4.io/v1.16/en/dev_setup/dev_env_mac)
- [PX4 v1.16 Gazebo simulation guide](https://docs.px4.io/v1.16/en/sim_gazebo_gz/)
- [Gazebo Harmonic macOS binary support](https://gazebosim.org/docs/harmonic/install_osx/)
