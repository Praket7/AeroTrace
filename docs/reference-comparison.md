# Reference comparison report

`aerotrace.reference_comparison.compare_log_segments` accepts two independently
selected, nonempty segments. Each selection identifies a segment, source, frame,
clock, samples, and optionally the reset counters to honor. Samples use integer
nanoseconds and PX4 local NED position components in metres, matching the
official [PX4 VehicleLocalPosition](https://docs.px4.io/main/en/msg_docs/VehicleLocalPosition)
definition. The caller must supply already decoded samples and truthful frame
and clock identities; this helper does not load or align ULog files.

The report keeps the two segment profiles separate. It includes each selection's
source and ID, time interval and duration, record count, valid and missing
component counts, observed component range/displacement/variation, complete 3-D
adjacent-pair count, observed 3-D path length when defined, and observed reset
boundary count. Time fields are in nanoseconds and position/path fields are in
metres. Missing components remain missing; no interpolation or cross-segment
sample pairing occurs. The two declared frame and clock labels must match, but
the caller's declarations and whether two clock labels name the same physical
clock are not independently verified.

Run the JSON-input CLI with a file containing exactly `{"segments": [A, B]}`:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/compare_log_segments.py selections.json
```

The deterministic output is a descriptive comparison. Segment differences do
not establish a causal effect: vehicle, policy, initial state, environment,
clock relationship, and recording conditions are not controlled or verified by
this utility. Missing records cannot be inferred from sparse observations.
PX4 ULog represents message-series timestamps in microseconds and requires
monotonic timestamps within a series; this report API expects the caller to
convert them to nanoseconds without reordering and to select reset-safe
segments. See the official [ULog format](https://docs.px4.io/main/en/dev_log/ulog_file_format#special-fields).

The synthetic unit tests check deterministic output, units, per-axis coverage,
missing values, and incompatible frame/clock rejection. No two recorded flight
segments were supplied for this increment, so no empirical comparison or
causal conclusion is reported.
