# Native integration attempt (AT-078)

At 2027-01-01 08:24 UTC, the documented local compatibility and live discovery path was attempted on Apple Silicon. No simulator was launched: the available PX4 checkout is outside this workspace's writable boundary, and building or launching it can write to that checkout. It also does not match the pinned profile and has uninitialized submodules. No camera or telemetry message type was observed, and no image or pose payload was received. The example topic names used below were diagnostic inputs, not discovered publishers.

The host reported macOS 27.3.1, Python 3.10.18 and `gz-sim` 8.16.0. The PX4 checkout was clean according to `git status --short`, at commit `bfb48ad17e1afbad2220207f51cf5fb7e3fc7cd0`, rather than the pinned v1.16.0 commit prefix `6ea3539`. `git submodule status` showed uninitialized entries. The host is outside the macOS 15 profile documented in [compatibility](compatibility.md); that is a qualification gap, not proof that simulation cannot run on this host.

Checks from the repository:

- `python3 scripts/preflight.py --px4-dir <local PX4 checkout>`: Python, Gazebo major version and SITL make target passed; host qualification, PX4 revision and submodules failed.
- `gz topic -l`: exit 0, empty output. This establishes only that discovery returned no topics during this attempt, not why.
- `python3 scripts/preflight.py --px4-dir <local PX4 checkout> --live --camera-topic /world/default/model/x500_0/link/camera_link/sensor/camera/image --telemetry-topic /world/default/model/x500_0/odometry`: exit 1, no topics discovered; no publisher types or payloads were inspected. The preflight expects `gz.msgs.Image` and `gz.msgs.Odometry`, but these are expected types, not observations.
- `python3 scripts/preflight.py --fixture fixtures/preflight-synthetic.json`: passed, explicitly synthetic and not live evidence.
- `python3 -m unittest discover -s tests -p 'test_preflight.py' -v`: eight tests passed. The printed live pass/fail lines are mocked test cases, not simulator observations.

The native camera and pose gate in PRD sections 12 and 27 remains open. The fixture does not establish clock alignment, camera-to-policy delivery, vehicle dynamics or physical realism (section 25). Next, provision the pinned checkout and its submodules in a writable environment, launch `make px4_sitl gz_x500_mono_cam` using the [documented setup](compatibility.md), discover actual topic names and types, and run the live preflight against those topics. Capture the observed results and investigate any unsupported telemetry type rather than relabeling it as odometry. The expected messages and version rationale are linked to primary PX4 and Gazebo sources in the compatibility document.
