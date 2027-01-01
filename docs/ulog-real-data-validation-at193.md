# Pinned ULog real-data validation (AT-193)

This report exercises the supported raw-log import and trajectory analysis paths against the locally supplied PX4/pyulog test recording. It is recorded-data parser and descriptive-analysis evidence only.

## Input identity and rights

| Field | Value |
|---|---|
| Registry ID | `px4-pyulog-sample` |
| Pinned source | [PX4/pyulog sample at commit `07efc5ba91eea280fa48b6f8a061c9512c7b5c2b`](https://github.com/PX4/pyulog/blob/07efc5ba91eea280fa48b6f8a061c9512c7b5c2b/test/sample.ulg) |
| Bytes | 4,053,364 |
| SHA-256 | `81952e6059bc095717e7911c010e07f85749d6b04d332a5ffc51575a3fd0a558` |
| Decoder | `pyulog==1.2.3` |
| Rights | **Unverified**. Upstream code licensing does not establish data-specific redistribution rights. Keep the recording outside Git and do not publish it or derived exports absent permission. |

The sample matched the checked-in registry size and SHA-256. The machine-local cache path is intentionally not recorded here.

## Commands and results

Commands ran from the repository root with `AEROTRACE_ULOG_ORACLE_PATH` set to the permitted cached sample and `PYTHONPATH` set to the supplied `pyulog==1.2.3` environment. Paths are expressed as environment variables so no machine-specific location is retained.

```sh
python3 scripts/reference_data.py px4-pyulog-sample --cache-dir "$AEROTRACE_REFERENCE_DIR"
shasum -a 256 "$AEROTRACE_ULOG_ORACLE_PATH"
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v \
  tests.test_ulog_import tests.test_ulog_oracle tests.test_reference_data
PYTHONDONTWRITEBYTECODE=1 python3 scripts/import_ulog.py \
  "$AEROTRACE_ULOG_ORACLE_PATH" > "$TMPDIR/at193-ulog-export.json"
PYTHONDONTWRITEBYTECODE=1 python3 scripts/evaluate_ulog_trajectory.py \
  "$AEROTRACE_ULOG_ORACLE_PATH" > "$TMPDIR/at193-trajectory-report.json"
```

The registry verification passed. The hash command returned the pinned digest. The focused suite passed **34 tests** after adding the AT-193 analysis regression. The import CLI emitted the version 1 `aerotrace-public-safe-ulog-export` envelope with no importer warnings: one local-position instance with 678 samples, one attitude instance with 6,461 samples, four command topic instances with 14,300 combined samples, four dropout marks, and zero observed status transitions. The CLI output attributes the recording source as not supplied and says rights must be verified before publication.

The trajectory command reported one 678-sample `px4_local_ned` estimator stream on `px4_boot_clock_unaligned`, spanning 68,829,880,000 ns. All 678 north/east position and velocity components are unavailable; down position is available for all samples. The report therefore has no complete 3D adjacent pairs and returns a null 3D path length. It records four dropout marks, but those marks are parser anchors and do not define trajectory gap boundaries. These are descriptive PX4 estimator outputs, not errors against reference truth.

The import CLI preserves the source ULog fields. Its explicit unsupported command-field inventory for this sample is:

- `actuator_controls_0`: `control[0]` through `control[7]` (no established units/interpretation in this importer).
- `vehicle_rates_setpoint`: scalar `thrust`.
- `vehicle_attitude_setpoint`: scalar `thrust`, `landing_gear`, `q_d_valid`, `roll_reset_integral`, `pitch_reset_integral`, `yaw_reset_integral`, `fw_control_yaw`, `disable_mc_yaw_control`, and `apply_flaps`.

Those values remain in output but are not interpreted. `actuator_outputs.output[]` remains tagged as vehicle-configured natural units. The sample lacks attitude reset fields. `vehicle_status` has 294 records, but its arming and navigation codes are both always 0, so no real state transition is observed. Local XY and VX/VY are invalid throughout. The direct decoder oracle checked imported timestamps and sample counts, all command field values and timestamps, recorded dropouts, and representative estimator/attitude values against `pyulog.ULog`.

## Limits

The upstream sample does not provide independent ground truth, and its flight conditions and firmware schema version are not established by this check. No PX4 boot-clock mapping to UTC or simulator time is present. This does not validate flight behavior, state-change handling on a changing real status stream, model accuracy, completeness, privacy of a real user recording, redistribution rights, replay synchronization, or a release acceptance gate. For format and message semantics, see the official [PX4 ULog format](https://docs.px4.io/main/en/dev_log/ulog_file_format), [VehicleLocalPosition](https://docs.px4.io/main/en/msg_docs/VehicleLocalPosition), [VehicleAttitude](https://docs.px4.io/main/en/msg_docs/VehicleAttitude), [VehicleRatesSetpoint](https://docs.px4.io/main/en/msg_docs/VehicleRatesSetpoint), and [ActuatorOutputs](https://docs.px4.io/main/en/msg_docs/ActuatorOutputs) references.
