# Native stream polling repair

## Bounded live drains

`NativeMavlinkReader.receive_available()` uses a nonblocking UDP socket and
returns after at most 64 datagrams or 5 ms of drain time. A subsequent call
continues with the same MAVLink parser, so buffered protocol state remains
available while each recorder loop regains control to check its deadline.
The Gazebo JSON topic queue is also drained at most once per queue capacity;
its producer can otherwise refill the queue while it is being consumed.
Both child readers terminate, wait briefly, and kill a still-running child on
close. The owned SITL launch closes its log if process creation is interrupted,
and native capture cleanup is entered for `KeyboardInterrupt`.

Python's socket API documents nonblocking mode and datagram receiving:
[socket.setblocking](https://docs.python.org/3/library/socket.html#socket.socket.setblocking)
and [socket.recvfrom](https://docs.python.org/3/library/socket.html#socket.socket.recvfrom).

The MAVLink receiver now performs one nonblocking `recvfrom` poll for
`recv(timeout=0)`, then returns `None` when no accepted target message is
available. Positive and unbounded timeouts continue to use bounded socket
waits, and existing loopback, dialect, and source identity filters remain in
place. Python's socket API documents zero as nonblocking mode and `recvfrom`
as the datagram receive operation: [Python socket documentation](https://docs.python.org/3/library/socket.html#socket.socket.settimeout).

Gazebo header `frame_id` is retained as `coordinate_frame_id`. The policy and
recording `frame_id` is a sample identity; the continuous camera stream adds a
monotonic receive sequence so repeated timestamps and static coordinate names
do not collapse distinct frames. Source timestamp and original header metadata
remain available. Mission polling retains independently arriving readiness
samples and uses bounded waits plus local freshness limits during commands.
After recorder close, each mission action's input frame ID is checked against
the recorded camera event IDs.

## Evidence

- Focused command: `python -m unittest tests.test_telemetry tests.test_gazebo_camera tests.test_gazebo_pose tests.test_policy_camera tests.test_run_native_cli tests.test_native_capture` — 31 tests passed, including real loopback UDP datagrams and the repository's protobuf JSON fixtures.
- Full command: `python -m unittest discover -s tests` — 406 tests ran; four failures and two errors remained. Two recording lifecycle subprocesses could not import `test_run_manifest` in their child interpreter. Two public asset provenance tests report missing `node_modules/three` build inputs. The other two failures were stale frame identity expectations and were corrected; the focused camera and policy tests pass afterward.
- Validation is simulated/test-fixture evidence. No native PX4/Gazebo mission, calibration, or physical behavior was executed or established by this repair.

## Continuous-input repair evidence (2027-01-01)

- Focused command: `python -m pytest -q tests/test_native_observation.py tests/test_native_mission.py tests/test_run_native_cli.py` — 19 passed. Coverage includes a continuously readable MAVLink socket capped per call, a concurrently replenished clock queue, recorder deadline progression under continuous telemetry input, and interrupted process creation cleanup.
- Full command with child-test import path: `PYTHONPATH=tests${PYTHONPATH:+:$PYTHONPATH} python -m pytest -q` — 433 passed, 2 failed, 7 warnings, 447 subtests passed. Both failures are the existing public asset provenance gate requiring four absent `node_modules/three` files (`LICENSE`, `three.core.js`, `three.module.js`, and `OrbitControls.js`). Running without `PYTHONPATH=tests` also caused three subprocess tests to fail importing `test_run_manifest`; the import-path retry removed those failures.
- The supplied operations configuration note records a temporary Gazebo server configuration change that omits an unused optical-flow plugin, with restoration afterward. No clean host PX4/Gazebo launch or live sensor capture was available in this checkout, so native host acceptance was not retried or claimed. P0-01 remains open.
