# Simulated mission state machine

`aerotrace.mission_state.MissionStateMachine` starts in acquisition and accepts `MissionEvent` values. Its declared transitions are:

| State | Event | Next state |
|---|---|---|
| acquisition | target acquired | approach |
| approach | target lost | acquisition |
| approach | within tolerance | hold |
| hold | target lost | acquisition |
| hold | outside tolerance | approach |
| hold | hold complete | success |
| acquisition, approach or hold | abort | failure |

Success and failure are terminal. Every other state/event pair raises `ValueError` without changing state. A new instance starts a new mission. The caller must derive events from valid, fresh observations and configured tolerance and hold-duration criteria; this module does not choose thresholds, measure time, prioritize simultaneous observations, or issue commands. In particular, loss of a frame stream must be detected by the caller rather than inferred from an absence of events. An abort records only the state change in memory; the eventual runner must record its cause and implement a safe simulated fallback. This is a lifecycle model, not evidence of vehicle hold or successful flight. PX4's [offboard mode documentation](https://docs.px4.io/v1.16/en/flight_modes/offboard.html) describes proof-of-life and offboard-loss behavior that a future integration must handle separately.

Evidence recorded 2027-01-01 07:26 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_mission_state.py' -v` passed three tests, covering all nine declared transitions, every undeclared state/event pair, terminal states and invalid event types. These are synthetic state-machine tests; no simulator, policy, recording, control runner or physical flight was exercised. Next connect a runner with explicit observation freshness, event ordering, thresholds, hold timing, event recording and simulated fallback, then validate a closed-loop run.
