# Performance regression review (AT-198)

Evidence recorded 2027-01-01 on the available Apple Silicon MacBook Air host
(macOS 27.3.1, arm64; Python 3.10.18). These are local synthetic/software
measurements. There is no target-hardware runtime profile, live Gazebo load,
or recorded browser run in this checkout.

## Replay index

The AT-170 recorded baseline used 9,000 samples with mutable 16 KiB payloads
and a 1,200-sample cap: 19.3 MiB traced peak and 0.0067 ms p95 seek. The same
benchmark and input were run twice here. Both runs retained 1,200 samples and
used 20,210,228 traced bytes (19.27 MiB); build times were 0.0222 and 0.0219 s.
Seek p95 was 0.0095 and 0.0163 ms. The memory result agrees with the recorded
baseline within rounding. Seek p95 is small in absolute terms and varies across
these two runs; the baseline does not preserve repeated raw samples, so this is
not enough evidence for a seek regression or algorithm change. The uncapped
comparison was not rerun because AT-170 already established the cap's memory
effect and this task targets regressions against the active capped path.

## Scene and importer

The existing scene evidence is source size and static object count, not a
runtime baseline. A bounded local call profile on `scene/manifests/courtyard.json`
(69,793 bytes, 154 objects) measured validation at 0.000566 s, native SDF
generation at 0.002829 s and browser JSON generation at 0.002405 s. Browser
output is 43,491 bytes, matching the AT-160 recorded source-size figure. These
single-process generation timings do not measure Gazebo rendering, browser
frame time, GPU work or a before/after runtime regression.

No ULog file is present and `pyulog` is unavailable, so actual importer
throughput could not be measured or compared. Synthetic JSON fixtures are not
ULog importer performance evidence. The installed importer tests remain useful
for functional behavior but cannot establish a throughput baseline.

## Reproduction and limits

Replay command (run twice for the measurements above):
`PYTHONPATH=.:tests PYTHONDONTWRITEBYTECODE=1 python3 scripts/benchmark_replay_index.py`.
Scene timings used `time.perf_counter()` around `validate`, `generate` and
`generate_browser`; Python documents this as a high-resolution duration clock
([time.perf_counter](https://docs.python.org/3/library/time.html#time.perf_counter)).
No code change was justified by the available comparative evidence. A target
review still needs repeated browser/GPU and Gazebo profiles, plus an authorized
ULog sample and pinned importer dependency, with same-host baselines for each.
