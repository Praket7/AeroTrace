# PX4 and Gazebo compatibility gate

## Pinned profile

`environment.json` pins the initial profile to PX4 v1.16.0 (commit prefix
`6ea3539`) and Gazebo Harmonic (`gz-sim` 8.x), on Apple Silicon and macOS 15
Sequoia. PX4 v1.16 identifies Harmonic LTS as its supported Gazebo release.
PX4's macOS guide documents Apple Silicon setup; Gazebo's macOS binary page
specifically documents Sequoia arm64. macOS releases outside that Gazebo
platform statement are unqualified here, even if Homebrew can build or install
the libraries.

Use the tagged PX4 setup rather than mixing a separate Homebrew Gazebo stack
into this profile:

```sh
git clone --branch v1.16.0 --recurse-submodules https://github.com/PX4/PX4-Autopilot.git
cd PX4-Autopilot
./Tools/setup/macos.sh --sim-tools
gz sim --versions
make px4_sitl gz_x500_mono_cam
```

The PX4 v1.16.0 release commit is signed and the release notes state that
Harmonic LTS replaced Garden as PX4's supported Gazebo version. The official
macOS setup helper is the versioned setup source. Run it only on the intended
setup machine: it installs toolchain components and dependencies. At this tag,
the helper installs Python requirements with `python3 -m pip install --user`;
it does not create the `.venv` described by the current main-branch macOS guide.
The selected profile therefore pins the host Python interpreter to 3.10.18 and
uses the tag's own requirements file.

## Python and dependency reproducibility

`environment.json` declares Python 3.10.18 for the compatibility profile. Put
that interpreter's `python3` first on `PATH` before running the PX4 setup helper,
and use the same interpreter for preflight. Check `python3 --version` and
`command -v python3` in that shell. The preflight checks its own interpreter,
not the interpreter used in an earlier setup invocation. Fixture mode checks
only the fixture and deliberately does not check the host environment.

AeroTrace's current scripts, package and tests use the Python standard library;
there is no third-party Python dependency to install for them. This is not a
fully reproducible PX4 installation: the tagged [PX4 requirements file](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/Tools/setup/requirements.txt)
contains unversioned and range-constrained packages, with transitive dependencies
also unresolved. The [setup helper](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/Tools/setup/macos.sh)
installs `future` separately and uses pip's user installation for the requirements;
it also installs Homebrew formulas without locking their versions. Pip, its
package index, package artifacts, the interpreter build, Homebrew formulas and
native transitive dependencies are not pinned by this repository. A fresh setup
can therefore resolve differently even with the same PX4 tag. No clean pinned
installation has been validated. After a successful setup on the supported host,
capture the resolved package and native tool versions and create and validate a
platform-specific lock before claiming reproducible installation.

## Executable checks

From this repository:

```sh
python3 scripts/preflight.py --px4-dir /path/to/PX4-Autopilot
```

The check verifies the exact declared Python release running preflight, the documented OS/architecture baseline, `gz sim --versions`
major version, exact PX4 tag and commit, and that PX4 exposes the SITL make
target. It does not launch a simulator. Once the pinned camera model is running,
list its actual topics, then pass one image topic and one telemetry topic:

```sh
gz topic -l
python3 scripts/preflight.py --px4-dir /path/to/PX4-Autopilot --live \
  --camera-topic /actual/camera/image/topic \
  --telemetry-topic /actual/telemetry/topic
```

Live mode requires distinct advertised topics, with publisher types `gz.msgs.Image`
and `gz.msgs.Odometry`, respectively. It reads one JSON message from each. The
image must have positive dimensions and row stride, and decoded data matching
stride times height; odometry must contain a finite position and a near-unit
orientation quaternion. Other telemetry types are not yet supported. Use topics
from the active run; names can include a model instance suffix. These checks do
not establish image quality, timestamp alignment, controller delivery, or
physical flight. Record topic names and outputs from the actual run with its
scene and software revisions. Topic discovery and subscription are separate, so
a publisher changing between them is not ruled out.

The offline fallback is deliberately marked synthetic:

```sh
python3 scripts/preflight.py --fixture fixtures/preflight-synthetic.json
```

That fixture exercises schema/report handling only. It is not PX4 output, a
Gazebo recording, or live integration evidence.

## Evidence on 2026-12-31

This machine reports Darwin arm64, macOS 27.3.1. Gazebo's official binary
compatibility page lists macOS 15 Sequoia arm64, so this host version is outside
the documented target. `gz sim --versions` returned `8.16.0`, matching the
Harmonic `gz-sim` major line. The Homebrew install is useful component evidence,
not proof that the PX4-pinned setup works on macOS 27.

The discovered `~/PX4-Autopilot` checkout was on branch `main`, commit
`bfb48ad17e1a`, with no exact release tag. Its submodule status showed multiple
uninitialized entries, and `gz topic -l` returned repeated `No route to host`
errors, meaning no Gazebo Transport publisher was available to inspect. Thus
there is no live camera or telemetry proof in this work block. The existing SITL
binary does not establish a successful camera-enabled launch. The checkout is
outside this workspace's writable root, so it was not retagged, updated, built,
or launched.

The blocker is both platform qualification (macOS 27 is not covered by the
Gazebo Sequoia binary statement) and absence of a running topic publisher from
which live messages can be received. `fixtures/preflight-synthetic.json` is the
available fixture path and is clearly labeled synthetic. The P0-01 live launch
acceptance remains open.

## Checks run

- `python3 -m unittest discover -s tests -v` — PASS, 2 tests.
- `python3 scripts/preflight.py --fixture fixtures/preflight-synthetic.json` —
  PASS, reports `synthetic data; not live evidence`.
- `python3 scripts/preflight.py --px4-dir ~/PX4-Autopilot` — reports FAIL for
  host support (Darwin 27.3.1 vs macOS 15), PASS for `gz-sim 8.16.0`, FAIL for
  PX4 ref (`main` / `bfb48ad17e1a`, expected `v1.16.0` / `6ea3539`), and PASS
  for make target availability; it also reports FAIL for uninitialized PX4
  submodules.
- `python3 scripts/preflight.py --live --camera-topic /world/default/model/x500_0/link/camera_link/sensor/camera/image --telemetry-topic /world/default/model/x500_0/odometry`
  — reports FAIL for host support, PASS for Gazebo version, BLOCKED because no
  pinned PX4 checkout was supplied, and FAIL because `gz topic -l` returned no
  topics. No camera or telemetry payload was received.

Primary sources:

- [PX4 macOS development environment](https://docs.px4.io/main/en/dev_setup/dev_env_mac)
- [PX4 Gazebo simulation and video streaming](https://docs.px4.io/main/en/sim_gazebo_gz/)
- [PX4 v1.16.0 release](https://github.com/PX4/PX4-Autopilot/releases/tag/v1.16.0)
- [PX4 v1.16.0 macOS setup script](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/Tools/setup/macos.sh)
- [Gazebo Harmonic binary installation on macOS](https://gazebosim.org/docs/harmonic/install_osx/)
- [Gazebo Harmonic supported platforms](https://gazebosim.org/docs/harmonic/install/)

## SUP-001 verification (2026-12-31)

- `python3 -m unittest discover -s tests -v` — PASS, 13 tests, including
  synthetic command responses for correct and incorrect types, empty or
  diagnostic-only output, invalid payloads and duplicate topics. These tests
  do not establish a live PX4/Gazebo connection.
- The prior live integration blocker above remains: no successful camera and
  odometry publisher run has been captured. Next, run the documented live
  command against the pinned SITL and record actual outputs.

The checks use the Gazebo Harmonic message definitions for
[Image](https://github.com/gazebosim/gz-msgs/blob/gz-msgs10/proto/gz/msgs/image.proto)
and [Odometry](https://github.com/gazebosim/gz-msgs/blob/gz-msgs10/proto/gz/msgs/odometry.proto),
and the [Pose definition](https://github.com/gazebosim/gz-msgs/blob/gz-msgs10/proto/gz/msgs/pose.proto).
The installed `gz topic --help` documents JSON output and topic info.

## SUP-002 verification (2026-12-31)

- `python3 -m unittest discover -s tests -v` — PASS, 14 tests. The Python
  check's matching and mismatch paths are exercised with a test manifest; the
  mismatch makes normal preflight return a nonzero status.
- `python3 scripts/preflight.py --fixture fixtures/preflight-synthetic.json` —
  PASS, synthetic fixture only.
- `python3 scripts/preflight.py` — exit 1: Python 3.15.3 differs from 3.10.18;
  host is outside the documented baseline, Gazebo reports 8.16.0, and no PX4
  checkout was supplied. Python 3.10.18 and a clean PX4 setup were not validated
  in this work block. The dependency limitations and next step are above.
- `git diff --check` — PASS.

## AT-121 native environment discovery (2027-01-01 15:18 UTC)

Preflight now prints the full `gz-sim` patch version and exact native command
versions for Git, Make, CMake, Ninja and Clang. It also reports the full PX4
HEAD, exact-tag result, recursive submodule counts, and whether the configured
camera SITL targets pass Make's dry-run. Failures include commands to inspect or
repair the detected condition. The profile remains pinned to PX4 v1.16.0 and
Gazebo Harmonic, following the [PX4 v1.16 macOS setup guide](https://docs.px4.io/v1.16/en/dev_setup/dev_env_mac),
the [versioned macOS setup script](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/Tools/setup/macos.sh),
and [PX4's v1.16 Gazebo simulation guide](https://docs.px4.io/v1.16/en/sim_gazebo_gz/).
The setup helper is the source for provisioning recommendations; the probe
reports command availability and does not install or modify system packages.

Commands run on this host:

```sh
python3 --version
sw_vers
uname -a
gz sim --versions
git --version
make --version
cmake --version
ninja --version
clang --version
xcode-select -p
git -C "$HOME/PX4-Autopilot" describe --tags --exact-match
git -C "$HOME/PX4-Autopilot" rev-parse HEAD
PYTHONDONTWRITEBYTECODE=1 python3 scripts/preflight.py --px4-dir "$HOME/PX4-Autopilot"
```

Observed: Python 3.10.18; Darwin/macOS 27.3.1 arm64; Gazebo `gz-sim`
8.16.0; Git 2.55.0; GNU Make 3.81; CMake 4.5.1; Apple clang 21.0.0. Ninja
was not found on `PATH`. Xcode Command Line Tools are selected at
`/Library/Developer/CommandLineTools`. The PX4 directory is on untagged `main`
at `bfb48ad17e1afbad2220207f51cf5fb7e3fc7cd0`; recursive status showed 9
initialized and 28 missing or changed entries. The dry-run camera targets
`px4_sitl gz_x500_mono_cam` are recognized. The full preflight therefore fails
on the unsupported host release, missing Ninja, wrong PX4 revision and
incomplete submodules. Gazebo's installed major version matches the profile,
but the result is component evidence only; the documented macOS binary target
is Sequoia arm64. No clean pinned setup or simulator launch was performed.

Next action on a supported host: use the documented clean recursive clone,
then run the v1.16.0 `Tools/setup/macos.sh --sim-tools` helper and repeat
preflight. On this host, `gz topic -l` was also run and returned `No route to
host`; no active publisher existed, so live camera or odometry was not
validated. `brew list --versions px4-dev cmake ninja python@3.10` could not
read a Homebrew lock under this sandbox (`Operation not permitted`); command
versions above came from executable version flags, not that inventory call.

Focused check: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v
tests.test_preflight` passed 10 tests. The tests cover exact version display,
missing-tool remediation, existing fixture checks, Python mismatch behavior,
and synthetic live message validation. None constitutes native launch or live
sensor evidence.
