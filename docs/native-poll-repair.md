# Native stream polling repair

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
