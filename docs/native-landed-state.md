# Native PX4 landed-state confirmation

The simulated native mission requests MAVLink `EXTENDED_SYS_STATE` (message
245) using `MAV_CMD_SET_MESSAGE_INTERVAL` at 50,000 microseconds (20 Hz) and
requires an accepted command ACK. PX4 must then report `MAV_LANDED_STATE_ON_GROUND`
from system 1/component 1 in a sample received within the configured telemetry
freshness bound. After hold, it sends `MAV_CMD_NAV_LAND` and requires PX4's
matching accepted `COMMAND_ACK`. PX4's normal multicopter Land mode autonomously
lands at the position where it was engaged. The runner changes its Offboard
target to zero and continues the required periodic setpoint stream until a PX4
heartbeat independently reports AUTO_LAND. It then stops Offboard setpoints,
keeps the GCS heartbeat alive, and waits within the landing deadline for a new,
fresh `ON_GROUND` report. A normal disarm request follows and must receive an
accepted ACK. No altitude estimate substitutes for touchdown evidence.

Command rejection, an observed PX4 failsafe status, missing mode confirmation,
stale or missing landed state, and timeout fail closed with the latest PX4
status text included where available. Setpoint sender errors and cleanup failures are persisted by the
mission evidence path. Disarm is never forced and no safety check is disabled.

Evidence records the NAV_LAND ACK, observed AUTO_LAND heartbeat, PX4 on-ground
transition and accepted disarm ACK separately. The implementation is
simulation-only and does not establish physical landing behavior.

Protocol basis:

- [MAVLink Common Message Set: `EXTENDED_SYS_STATE` and landed-state enum](https://mavlink.io/en/messages/common): `ON_GROUND` is value 1; `IN_AIR` is value 2.
- [MAVLink message rates](https://mavlink.io/en/guide/message_rates.html): `MAV_CMD_SET_MESSAGE_INTERVAL` changes an individual message's link rate.
- [PX4 v1.16 land detector](https://docs.px4.io/v1.16/en/advanced_config/land_detector): landed state is determined by PX4's land detector, with configured thresholds and delays.
- [PX4 v1.16 Land Mode (Multicopter)](https://docs.px4.io/v1.16/en/flight_modes_mc/land): Land mode is autonomous and can be triggered with `MAV_CMD_NAV_LAND` or by switching to Land mode.
- [PX4 v1.16 custom-mode definitions](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/src/modules/commander/px4_custom_mode.h): AUTO main mode is 4 and AUTO_LAND submode is 6 in PX4's packed custom mode.

## Verification record

Prior private native run evidence was inspected before this repair. One run reached
0.149 m in PX4 local-position telemetry, then its normal disarm command received
`MAV_RESULT_DENIED`; PX4 `STATUSTEXT` said `Disarming denied: not landed`. A
second run recorded 0.135 m and timed out without fresh `ON_GROUND`; its PX4
console log included `Failsafe activated`. These records establish that the
old altitude threshold did not establish touchdown. No NAV_LAND request or
independent Land-mode observation existed in those runs. Raw host artifacts
remain outside this repository.

On 2027-01-02 00:37 UTC, a local-only mission retry was attempted with the
provided PX4 checkout. It stopped during owned SITL startup before camera
readiness or any flight command: `/bin/ps` was denied by the execution
environment, and the checkout's Makefile passed unsupported
`--no-print-directory` to Ninja 1.13.2. The CLI consequently reported that
the owned PX4 process was not running. This retry provides no landing or mode
evidence.

Focused unit evidence covers matching and rejected NAV_LAND ACKs, delayed
AUTO_LAND heartbeat observation, wrong-mode and missing-heartbeat behavior,
explicit failsafe text detection,
delayed on-ground confirmation, zero-setpoint handoff ordering, and preserving
the launcher heartbeat transport while stopping Offboard setpoints. Those
checks use synthetic MAVLink packets and mission fixtures; they do not replace
a successful PX4/Gazebo run. The latest hosted Checks run at inspection was
successful on base revision `1155c5a9b7ce7833a98fc6b706c449667de1275d`;
`fast-unit` and both scene-determinism jobs passed, while `real-data`,
`native-integration`, and `browser` were skipped. It does not validate this
uncommitted handoff patch. No commit or push was made.
