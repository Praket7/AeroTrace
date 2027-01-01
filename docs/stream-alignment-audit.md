# Stream alignment audit

`aerotrace.stream_alignment_audit.audit_stream_alignment` summarizes named
streams whose integer timestamps are already known to share one clock. It
reports sample count and range, each stream's observed span as a fraction of
the union window, nearest-neighbor skew statistics and samples within a caller
limit. It reports gaps only when the caller supplies an expected period; a gap
is an interval longer than 1.5 periods and the missing-period count is an
estimate. The helper rejects duplicate and non-increasing timestamps. It does
not map clocks, infer a period, pair records semantically, interpolate, or
prove that a stream is complete. Its nearest-neighbor comparisons are timing
proximity summaries, not claims that samples represent the same physical
instant.

PX4 ULog timestamps are in microseconds, and the official [ULog format
specification](https://docs.px4.io/main/en/dev_log/ulog_file_format#special-fields)
defines them as PX4 system timestamps with monotonicity required within each
subscription. Conversion below multiplies those source values by 1,000 to
obtain nanoseconds; no simulation-clock mapping is implied. Fields and topic
interpretations follow the official [VehicleLocalPosition
message](https://docs.px4.io/main/en/msg_docs/VehicleLocalPosition) and
[VehicleAttitudeSetpoint
message](https://docs.px4.io/main/en/msg_docs/VehicleAttitudeSetpoint).

## Evidence captured 2027-01-01

Focused constructed-fixture validation:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_stream_alignment_audit
```

All 3 tests passed. The paired fixture has explicit camera, action and pose
timestamps and checks coverage, nearest skew and a declared-period gap. A
second case ensures an absent camera stays empty while action/pose timing is
reported. Invalid ordering and timestamps are rejected.

The audit was also run against the manifest-pinned external PX4/pyulog sample
(`reference-data/manifest.json`, 4,053,364 bytes; SHA-256
`81952e6059bc095717e7911c010e07f85749d6b04d332a5ffc51575a3fd0a558`) using
direct `pyulog` timestamp arrays. `vehicle_attitude_setpoint` is the action
proxy and `vehicle_local_position` is the pose proxy. The sample contained
3,272 setpoint records over source timestamps 112,572,924–181,472,782 us and
678 local-position records over 112,571,708–181,401,588 us. It contained no
camera capture records, so camera coverage and camera-to-action/pose skew are
unavailable. Median inter-record intervals were used as declared diagnostic
periods (20,040,000 ns action; 100,081,000 ns pose). Under the helper's 1.5x
threshold, the setpoint stream had 81 gap intervals (84 estimated missing
periods); local position had 1 (1 estimated missing period). With a declared
5,000,000 ns nearest-sample skew limit, action samples had 319/3,272 (9.75%)
within that distance of a pose sample; median nearest skew was 28,334,500 ns,
maximum 78,913,000 ns. Pose samples had 319/678 (47.05%) within the same limit;
median nearest skew was 8,336,000 ns, maximum 11,534,000 ns. Asymmetric
coverage follows from the different rates and finite stream windows.

This is recorded-log timestamp evidence for the two PX4 streams only, not a
camera/action/pose aligned run. Median-period gap counts are diagnostics rather
than confirmed dropped records: irregular publishing can produce them, while
loss before logging can be invisible. Nearest skew is not synchronization
uncertainty, exact pairing, or physical lag. The sample is not independently
validated flight ground truth and its data-specific redistribution rights
remain unverified. No simulation-clock mapping or end-to-end replay acceptance
is established.

Reproduce the recorded-log audit with the operator-supplied sample path:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/audit_stream_alignment.py "$AEROTRACE_ULOG_ORACLE_PATH"
```

The script reads instance 0 of each available PX4 topic, retains original
record order, labels the camera stream empty, and chooses the median observed
inter-record interval as a diagnostic period. The report uses a 5 ms skew
limit. It requires the optional `pyulog==1.2.3` dependency. It does not merge
multiple topic instances; inspect those separately before applying this
summary to a log with more than one instance.
