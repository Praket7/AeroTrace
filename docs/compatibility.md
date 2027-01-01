# PX4 and Gazebo compatibility gate

## Supported pinned profile

The supported setup target for this recipe is Apple Silicon (arm64) running macOS 15 Sequoia, CPython 3.10.18, PX4-Autopilot v1.16.0 at full commit `6ea3539157ca358c70a515878b77077af7d4611d`, and Gazebo Harmonic (`gz-sim` major 8). PX4 v1.16 documents Harmonic as its Gazebo release; Gazebo's binary page identifies Sequoia arm64 as the prebuilt macOS target. This pins source and Python package inputs. Homebrew formula revisions and native transitive dependencies remain managed by Homebrew and are not fully locked by this repository.

PX4 v1.16.0's tagged macOS helper has a clean-host defect: with `--sim-tools`, it attempts `brew install px4-sim` only if `brew ls --versions px4-sim` already succeeds, or if `--reinstall` was passed. A new host without the formula skips the simulator package. The recipe below installs it explicitly before invoking the helper, so the helper's branch sees it and does not silently skip it. This finding is from the versioned [PX4 setup script](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/Tools/setup/macos.sh).

## Clean setup

Run these commands on the supported macOS 15 arm64 host. Install Xcode Command Line Tools first if they are not already present. The first two commands install the exact Python interpreter with pyenv; keep this version first on `PATH` for all later setup and checks.

```sh
brew install pyenv
eval "$(pyenv init - zsh)"
pyenv install 3.10.18
pyenv local 3.10.18
python3 --version

mkdir -p "$HOME/src"
git clone --branch v1.16.0 --recurse-submodules https://github.com/PX4/PX4-Autopilot.git "$HOME/src/PX4-Autopilot"
cd "$HOME/src/PX4-Autopilot"
test "$(git rev-parse HEAD)" = 6ea3539157ca358c70a515878b77077af7d4611d
git submodule update --init --recursive
brew tap PX4/px4
brew install px4-sim
./Tools/setup/macos.sh --sim-tools
```

From the AeroTrace checkout, reapply the hash-locked Python dependency set after the upstream helper (which otherwise resolves unpinned requirements):

```sh
python3 -m pip install --user --require-hashes \
  -r locks/px4-v1.16.0-macos-arm64-py310.lock
python3 scripts/preflight.py --px4-dir "$HOME/src/PX4-Autopilot"
```

The lock contains the complete dependency resolution for the tagged PX4 requirements file on arm64 / CPython 3.10.18, with exact versions and SHA-256 hashes. It was resolved in a fresh venv with pip 23.0.1 on 2027-01-01. The pinned source requirements file has SHA-256 `4d7629de0147b76b8b74cdb2b60039f6dcab61f11ecf7bb938839e85b86027f3`; the lock is in `locks/px4-v1.16.0-macos-arm64-py310.lock`. Revalidate the lock using `python3 -m pip install --dry-run --require-hashes --ignore-installed -r locks/px4-v1.16.0-macos-arm64-py310.lock`. Updating PX4 or the lock requires regenerating and reviewing this resolved set.

## Launch and smoke evidence

Use the local supervisor from the AeroTrace checkout to launch the camera vehicle with the documented PX4 make target:

```sh
python3 scripts/sitl_supervisor.py --px4-dir "$HOME/src/PX4-Autopilot" \
  --startup-timeout 30 --log "$TMPDIR/aerotrace-sitl/camera-sitl.log"
```

The supervisor starts only the pinned `make px4_sitl gz_x500_mono_cam` command, appends stdout and stderr to the chosen log, and requires the process to remain alive for the startup window. If it exits during that window, startup fails with the status and log path. Ctrl-C sends termination to the process group and escalates after five seconds. It stays attached after the startup window; stopping it stops the supervised launch. Supply `--udp-port PORT` once per locally-bound UDP port your site configuration requires to be free; the supervisor probes those loopback ports before launch and aborts on a conflict. The probe is not a reservation, so another process can claim a port in the gap. No port is assumed by default because PX4's v1.16 guide distinguishes remote MAVLink ports from local UDP ports and says startup scripts specify them; the Gazebo integration directly uses Gazebo APIs. A surviving process is not proof of Gazebo readiness or sensor delivery; use the live preflight below for those checks. See the [PX4 v1.16 simulation port and launch reference](https://docs.px4.io/v1.16/en/simulation/). This is local process supervision only, with no daemon, remote control or multi-instance management.

In a second terminal configured with the same Python and environment, from AeroTrace:

```sh
python3 scripts/preflight.py --px4-dir "$HOME/src/PX4-Autopilot"
gz topic -l
python3 scripts/preflight.py --px4-dir "$HOME/src/PX4-Autopilot" --live \
  --camera-topic /actual/camera/image/topic \
  --telemetry-topic /actual/odometry/topic
```

Use actual names printed by `gz topic -l`; model instance suffixes can vary. Live mode currently requires distinct Gazebo topics of `gz.msgs.Image` and `gz.msgs.Odometry` and reads one payload from each. It validates payload shape and finite pose data, not image quality, timestamp alignment, controller delivery, or physical flight. Save actual outputs and versions as evidence for P0-01; do not substitute fixture output.

## Lock and platform limits

`environment.json` identifies the supported platform and source versions. The Python lock records 51 exact distributions and artifact hashes, validated with pip's `--require-hashes` dry run in a fresh venv. This gives reviewable dependency lock evidence for the Python side, not a complete machine image. Homebrew's `px4-sim`, `px4-dev`, and their transitive native formulae are not version-locked here; record `brew list --versions` and `gz sim --versions` from each accepted setup. For stronger native reproducibility, a reviewed Homebrew bottle/formula snapshot is still needed. The PX4 setup helper itself is versioned by the checkout and is not downloaded from the moving `main` branch.

The current development machine reports macOS 27.3.0 arm64 and `gz-sim 8.16.0`. It is outside Gazebo's documented macOS 15 binary target, so it cannot validate the supported clean setup. No clean macOS 15 machine was available during this work. The supported launch and live topic steps are therefore documented but untested here; P0-01 remains open.

## Synthetic fallback

```sh
python3 scripts/preflight.py --fixture fixtures/preflight-synthetic.json
```

This validates fixture/report handling only. It is not PX4 output, a Gazebo recording, or live integration evidence.

## Primary sources

- [PX4 v1.16 macOS development environment](https://docs.px4.io/v1.16/en/dev_setup/dev_env_mac)
- [PX4 v1.16 Gazebo simulation guide](https://docs.px4.io/v1.16/en/sim_gazebo_gz/)
- [PX4 v1.16.0 release](https://github.com/PX4/PX4-Autopilot/releases/tag/v1.16.0)
- [PX4 v1.16.0 macOS setup helper](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/Tools/setup/macos.sh)
- [PX4 v1.16.0 Python requirements](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/Tools/setup/requirements.txt)
- [Gazebo Harmonic binary installation on macOS](https://gazebosim.org/docs/harmonic/install_osx/)
