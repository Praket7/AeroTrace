# Independent ULog importer oracle

`tests.test_ulog_oracle` is an opt-in integration check for the supported
`vehicle_local_position`, `vehicle_attitude`, and `vehicle_status` subsets,
plus separately imported setpoint and actuator topics.
Install `pyulog==1.2.3` in the active Python environment and provide an explicit
local log path in `AEROTRACE_ULOG_ORACLE_PATH`. It does not search relative to
the checkout. The test verifies the manifest-pinned byte count and SHA-256,
then compares instance IDs, every timestamp and sample count with a direct
`pyulog.ULog` decode. At the first, middle and last estimate sample it also
compares position and velocity components, applying the topic validity flags.
For command topics it compares every decoded field at every record timestamp,
including `timestamp_sample` where present. A compact JSON provenance line is
printed on success.

Run it from the repository root:

```sh
AEROTRACE_ULOG_ORACLE_PATH=/path/to/px4-pyulog-sample.ulg \
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_ulog_oracle
```

The pinned sample is the PX4/pyulog upstream test asset at commit
`07efc5ba91eea280fa48b6f8a061c9512c7b5c2b`; its manifest records 4,053,364
bytes and SHA-256
`81952e6059bc095717e7911c010e07f85749d6b04d332a5ffc51575a3fd0a558`.
The rights status is **unverified**, so use an authorized local copy and keep
the bytes out of Git. The decoder source and ULog layout are documented by
[PX4 pyulog at the pinned commit](https://github.com/PX4/pyulog/tree/07efc5ba91eea280fa48b6f8a061c9512c7b5c2b)
and the [PX4 ULog format specification](https://docs.px4.io/main/en/dev_log/ulog_file_format).
The local-position fields follow the [PX4 VehicleLocalPosition message
definition](https://docs.px4.io/main/en/msg_docs/VehicleLocalPosition). The
attitude quaternion order and FRD-to-NED rotation follow the [PX4
VehicleAttitude definition](https://docs.px4.io/main/en/msg_docs/VehicleAttitude).
Arming and navigation enum labels are scoped to the versioned [PX4-Autopilot
v1.14.0 `VehicleStatus.msg`](https://github.com/PX4/PX4-Autopilot/blob/v1.14.0/msg/VehicleStatus.msg);
numeric values remain preserved because the ULog does not establish the
firmware definition version.
Setpoint semantics are referenced to the official [VehicleAttitudeSetpoint](https://docs.px4.io/main/en/msg_docs/VehicleAttitudeSetpoint)
and [VehicleRatesSetpoint](https://docs.px4.io/main/en/msg_docs/VehicleRatesSetpoint)
message definitions; actuator output values follow [ActuatorOutputs](https://docs.px4.io/main/en/msg_docs/ActuatorOutputs),
whose natural units depend on vehicle configuration. Fields outside the
importer's explicit unit map remain preserved and are reported as unsupported
instead of receiving guessed units.

## Evidence captured 2027-01-01

Command used in the isolated checkout (the path is supplied by the operator
and is deliberately not embedded in test code):

```sh
AEROTRACE_ULOG_ORACLE_PATH="$AEROTRACE_REFERENCE_DIR/px4-pyulog-sample.ulg" \
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_ulog_oracle
```

`AEROTRACE_REFERENCE_DIR` was set to the operations reference-data directory.
The test ran (not skipped) with `pyulog 1.2.3`, verified the pinned 4,053,364
bytes and SHA-256, and matched all 678 local-position timestamps/samples and
all 6,461 attitude timestamps/samples. Direct decoding confirmed one
`vehicle_status` instance with 294 timestamped records; its only arming and
navigation values were 0, and the importer output matched the resulting zero
transitions. The 0 transition count is observed
sample coverage, not evidence that changing-state transitions occurred. At the
first, middle and last attitude samples it also compared the normalized
Hamilton `(w,x,y,z)` quaternion against direct decoding. The compact report
records selected attitude values and the local-position and status checks.

| Instance | Index | `timestamp_us` | `z` (m, NED) | `vz` (m/s, NED) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 112571708 | 0.0983847827 | 0.1056096405 |
| 0 | 339 | 146990217 | 0.0963953361 | 0.0797184110 |
| 0 | 677 | 181401588 | 0.0947347507 | 0.0627894029 |

Horizontal position and velocity are `null` at these selected samples because
their corresponding PX4 validity flags are false. The report provenance is:
asset `px4-pyulog-sample`; source URL and pinned hash above; topic
`vehicle_local_position`; one instance; 678 samples; interpretation: PX4
estimator outputs, not independent ground truth.

The compared PX4 position, velocity and attitude values are estimator outputs. This
oracle establishes agreement between two decoders of the same recorded file;
it does not provide independent ground truth, establish sensor accuracy,
verify flight conditions, prove log completeness, or establish redistribution
rights. It does not test timestamp synchronization to simulation or UTC,
attitude reset handling on this sample (the attitude reset fields are absent),
transition handling on a changing real `vehicle_status` topic, replay
integration, or physical acceptance gates.
