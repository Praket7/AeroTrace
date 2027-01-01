# Recording contracts, version 1

`aerotrace.schema.validate(record)` validates one Python dictionary representing a JSON object and returns it unchanged, or raises `ValidationError`. Every record has `type` and integer `schema_version: 1`; unknown fields and versions are rejected. UTF-8 JSON is the intended interchange encoding. This is a software-checked contract, not a recorder, bundle validator, or live integration. References and IDs are not resolved across records. Configuration objects are opaque JSON and need domain-specific validation before use. No policy bounds are implied by the action shape.

| Type | Additional required fields |
|---|---|
| `run` | `run_id`, `scene_id`, `code_revision`, `px4_version`, `gazebo_version`, `world_sha256`, `policy_id`, `started_utc`, `simulation_clock`, `vehicle_parameters`, `camera_configuration`, `perturbation_schedule`, `random_seeds`, `machine` |
| `scene` | `scene_id`, `world_frame`, `length_unit` (`m`), `world_sha256` |
| `frame` | `run_id`, `frame_id`, `camera_frame`, `capture`, `delivery`, `artifact`, `role` (`raw`, `delivered`, `observer`) |
| `pose` | `run_id`, `stamp`, `reference_frame`, `body_frame`, `position_m`, `orientation_xyzw` |
| `action` | `run_id`, `stamp`, `policy_id`, `input_frame_id`, `reference_frame`, `velocity_m_s`, `yaw_rate_rad_s` |
| `event` | `run_id`, `stamp`, `event_id`, `severity` (`info`, `warning`, `error`), `message` |

IDs, frame names, artifact references and version strings are nonempty strings; hashes are lowercase SHA-256 hex. Run configuration, machine and seeds are objects; seed values are nonnegative integers. The perturbation schedule is an array. Times are integer nanoseconds; `started_utc` and arrival times are UTC RFC 3339 strings ending in `Z` (up to microsecond precision). A stamp contains `source_clock`, `source_time_ns`, `arrival_utc`, `sim_time_ns`, and `alignment_uncertainty_ns`. Set the last two to null when alignment is unreliable; otherwise both are nonnegative integers. The uncertainty is a reported mapping bound in nanoseconds, not one calculated by this library. Simulation times are relative to the named run clock; clock resets require a separate run. Capture and delivery are separate stamps. When both have simulation times, delivery cannot precede capture. Original source timestamps are retained even when unaligned.

Positions are meters; velocities are meters per second; yaw rate is radians per second. Orientations are unit quaternions in `[x,y,z,w]` order, representing the active rotation from the named body frame into the named reference frame. Frame names must be defined by the producer; the validator does not infer axes or origin from a name. Scene/world frames must not be assumed aligned with PX4's local frame.

Numeric vector components and yaw rates must be finite and convertible to the runtime's floating-point format; oversized integers raise `ValidationError`.

`enu_to_ned` and `ned_to_enu` transform points when the axes are east-north-up and north-east-down respectively, and the NED origin is explicitly supplied in ENU meters. They assume aligned cardinal axes and no additional yaw. `enu_flu_to_ned_frd` converts body-to-world orientation for ENU/FLU to NED/FRD under the same axis alignment. Quaternion signs are equivalent. These helpers do not estimate origin or heading alignment. PX4 documents its NED/FRD and ROS ENU/FLU distinctions and the need to convert both vectors and attitudes in its [ROS 2 guide](https://docs.px4.io/v1.16/en/ros2/user_guide); its [offboard documentation](https://docs.px4.io/v1.16/en/flight_modes_fw/offboard) specifies NED setpoint units. The same ROS 2 guide describes simulation clock use. Actual message definitions and clock mappings must be verified at integration time.

## Evidence and next steps

On 2026-12-31, `python3 -m unittest discover -s tests -v` passed 8 tests, including synthetic valid and invalid records, unaligned timestamps, translated origins, inverse point transformation and known attitude rotations. These are synthetic checks; no camera, telemetry, physical flight, clock mapping or replay has been validated. Next integrate producer-specific message conversion, resolve artifact and ID references, validate clock mappings, and add bundle-level checks when recording exists.

On 2027-01-01, `python3 -m unittest discover -s tests -v` passed 19 tests, including rejection of positive and negative oversized integers in synthetic vectors and quaternion inputs. These checks do not extend the live integration evidence above.
