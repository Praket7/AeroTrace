# Trajectory error metrics

`aerotrace.trajectory_metrics.trajectory_error(actual, reference, frame=..., clock=...)` compares 3-D Cartesian positions in metres. For position error, supply estimates as actual and truth as reference; for tracking error, supply vehicle positions as actual and commanded-path positions sampled at the same times as reference. Each input is an iterable of `(time_ns, position)` pairs, where position is three coordinates or `None`. Time is nonnegative integer nanoseconds on the declared clock. The caller must transform positions into the same named coordinate frame and map clocks before calling; the function records these declarations but cannot verify them. See [clock mapping](clock-mapping.md) for mapping limitations and timing uncertainty.

The metric joins the union of timestamps by exact equality, without interpolation, nearest-neighbor matching, or extrapolation. Each timestamp reports Euclidean error in metres or `None` and flags each unavailable side, whether absent or explicitly `None`. Duplicate timestamps and nonfinite coordinates are rejected. The matched and missing counts describe timestamps in the union, not duration or expected sampling coverage; an entirely absent interval cannot be inferred from these inputs. The mean, root mean square, and maximum are sample-weighted Euclidean errors over matched samples only and are `None` when none match. Irregular sampling can bias aggregates; inspect per-sample results and sampling intervals. No threshold or mission outcome is implied.


## Imported estimate profile

`trajectory_profile` summarizes one imported estimate stream without a truth
comparison. It reports component-wise coverage, range, first-to-last
displacement, observed total variation, record timing, and complete 3-D
adjacent-pair path length where available. A pair is excluded if a required
component is unavailable or any supplied reset counter is missing or changes.
It does not interpolate or bridge gaps. Per-axis first-to-last displacement is
undefined when supplied reset counters change between the first and last valid
observations, so a coordinate difference across a reset is not reported as
displacement. `scripts/evaluate_ulog_trajectory.py`
imports supported `vehicle_local_position` samples and emits this profile per
instance. The importer labels positions as PX4 local NED metres and timestamps
as boot-clock microseconds; PX4 documents the position validity and reset
fields in [`VehicleLocalPosition`](https://docs.px4.io/main/en/msg_docs/VehicleLocalPosition).
The ULog timestamp is not converted to simulation time, and the local origin
is not transformed. Consequently, these values describe the logged estimator
stream, not trajectory accuracy or error. The official
[`ULog format`](https://docs.px4.io/main/en/dev_log/ulog_file_format) defines
dropout messages as logging loss; importer dropout anchors are listed without
inventing affected position intervals.

Evidence recorded 2027-01-01 in the isolated checkout. The pinned upstream
sample was supplied via `AEROTRACE_ULOG_ORACLE_PATH`, and the active
`PYTHONPATH` supplied `pyulog==1.2.3`:

```sh
PYTHONPATH="$PYTHONPATH" PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_trajectory_metrics tests.test_ulog_import tests.test_ulog_oracle tests.test_reference_data
PYTHONPATH="$PYTHONPATH" AEROTRACE_ULOG_ORACLE_PATH="$AEROTRACE_ULOG_ORACLE_PATH" PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_ulog_oracle
PYTHONPATH="$PYTHONPATH" PYTHONDONTWRITEBYTECODE=1 python3 scripts/evaluate_ulog_trajectory.py "$AEROTRACE_ULOG_ORACLE_PATH"
```

The combined focused run passed 35 tests; the separately invoked real-log
oracle passed without skipping. It verified the manifest-pinned 4,053,364
bytes and SHA-256, all 678 local-position records and timestamps, every
present reset field at every record, and exact dropout records/durations
against direct `pyulog.ULog` decoding. It observed four local-position reset
counters (`xy`, `z`, `vxy`, `vz`) and zero changes in each; no attitude reset
fields occur in this sample. The oracle also compared each imported reset
counter transition count with the transition count calculated from direct
decoder values and asserted dropout count and total duration against direct
decoding.

For local-position instance 0, the imported profile reported 678 records over
68.82988 s of PX4 boot-clock time, median record interval 100.081 ms, and 678
valid down-position samples. Down ranged from 0.0935219303 to 0.1074490473 m
(range 0.0139271170 m), with first-to-last displacement -0.0036500320 m and
adjacent-sample total variation 0.1364286616 m. North and east were unavailable
at all 678 records, so complete 3-D path length is unavailable (0 eligible
pairs). The importer reported four dropout marks with durations 0, 26, 31 and
62 ms; these are logging marks, not proven position gaps. The sample's exact
flight conditions and data-specific redistribution rights remain unverified.
This is decoder interoperability and descriptive estimator-stream evidence,
not independent truth, estimator accuracy, physical validation, or simulator
clock alignment.
