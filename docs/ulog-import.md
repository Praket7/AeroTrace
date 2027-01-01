# PX4 ULog import

`scripts/import_ulog.py path/to/flight.ulg` prints JSON for a local recorded ULog. Install the optional decoder in a virtual environment: `python3 -m pip install 'pyulog==1.2.3'`. The [PX4 pyulog project](https://github.com/PX4/pyulog) provides the decoder; the [PX4 ULog format](https://docs.px4.io/main/en/dev_log/ulog_file_format) describes its self-describing messages. Only version 1 ULog headers are accepted. Decoder errors, reported corruption, and truncated packet headers or payloads fail the import. An empty or missing topic is reported as a warning. The input should remain unchanged during import.

The supported subset is `vehicle_local_position`, all available instances. The [PX4 message definition](https://docs.px4.io/main/en/msg_docs/VehicleLocalPosition) defines the local NED frame, position in meters, velocity in meters per second, and validity flags. Each output sample retains `timestamp` as integer `timestamp_us`, microseconds in the PX4 boot clock. This is **not** UTC or simulation time: no clock synchronization, drift estimate or origin transform is inferred. NED origin and estimator resets are not mapped to the AeroTrace scene. The imported estimate is not independent ground truth.

| PX4 fields | Output | Availability |
|---|---|---|
| `timestamp` | `timestamp_us` | Required for samples; missing is reported |
| `x`, `y`, `z` | `position_ned_m` | `xy_valid` gates x/y; `z_valid` gates z |
| `vx`, `vy`, `vz` | `velocity_ned_m_s` | `v_xy_valid` gates vx/vy; `v_z_valid` gates vz |

Missing fields are listed per instance. A missing field, missing validity flag, false validity flag or nonfinite component yields `null` and identifies the component in `unavailable`; no zeros are substituted. Other topics, reset counters, dropouts, camera data and attitude are not imported. The output is a standalone analysis interchange, not integrated into the replay UI. ULog may contain gaps or data not captured by the logger, and this importer does not prove completeness. Use permitted local logs only; do not commit private flight logs.

Evidence at 2027-01-01 12:52 UTC: `PYTHONPATH=/tmp/aerotrace-at092-pyulog PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_ulog_import.py' -v` passed 3 tests using pyulog 1.2.3 installed separately. Tests construct invented binary ULogs, exercise values, validity and missing fields/topic, and reject invalid headers and truncated packets. No real flight log, physical flight, or replay integration was validated. Next validate against a permitted recorded PX4 log and characterize resets and dropouts before time-aligned analysis.
