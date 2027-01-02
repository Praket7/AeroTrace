# Native recording replay export

Export a finalized native run on the host that contains the recording. Choose a new output path; the command will fail if it already exists.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 scripts/export_native_recording.py \
  /path/to/native-run-directory /path/to/new-replay-bundle
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 scripts/replay_bundle.py \
  /path/to/new-replay-bundle --seek-ns 0 --seek-ns 500000000
```

The exporter accepts only lifecycle status `complete`, verifies the native run manifest and camera hashes, validates every event line and camera reference, bounds input and output bytes (64 MiB default), and publishes the finished directory with an atomic no-replace rename. `--max-bytes N` changes the byte ceiling. Keep the native run and bundle local if they contain private coordinates or camera data.

Camera bytes are copied unchanged and retain each frame's SHA-256, frame ID, dimensions, encoding, source clock and source timestamp. `camera-index.json` contains all captured camera entries; the replay index consumes them for inclusive seeks. The native manifest carries the machine-readable `simulation_clock_id` (`gazebo_sim_time_ns`) alongside its human-readable description. Export accepts that identity, or the exact legacy builder description from verified older manifests; arbitrary prose is rejected. Camera frames must declare that exact domain. PX4 `LOCAL_POSITION_NED` timestamps are boot milliseconds (`px4_boot_ms`) and are not aligned to Gazebo by the capture contract. Every telemetry event is retained in `native-telemetry.jsonl` with its original fields and an explicit mapping status. It enters simulation-time seeks only when its declared clock exactly matches the simulation clock; no offset or mapping is inferred. Policy events remain preserved in `policy-events.jsonl`; mission evidence is copied when present. The original run manifest bytes are also retained as `native-source-manifest.json`; the replay manifest adds the exported telemetry reference. These evidence artifacts are integrity checked by the bundle inventory but are not time-indexed by the existing replay consumer.

This export does not authenticate a manifest or establish that a caller's clock labels are truthful. It cannot replay PX4-clock telemetry against Gazebo simulation time without an explicit, validated same-event mapping and uncertainty contract in the recording. It also does not make native camera images available to the current browser fixture path; the demonstrated import and seek path is the Python replay consumer.

Evidence: `tests.test_native_export` uses generated fixtures matching the recorder schemas (Gazebo camera acquisition nanoseconds and PX4 boot-millisecond telemetry), not host recording bytes. It verifies unaligned telemetry survives import while remaining excluded from simulation-time seeks, plus rejection of unknown camera and manifest clocks. It checks byte preservation, inventory import, deterministic repeated exports, camera seeks, corrupt hashes, traversal, interrupted lifecycle, clock mismatch and existing-output refusal. No private host recording was available in this checkout, so no real native export was run. Hash behavior follows Python's documented [hashlib](https://docs.python.org/3/library/hashlib.html); directory publication uses the platform's documented `renamex_np`/`renameat2` no-replace flags.

The no-replace publication flags are `RENAME_EXCL` for macOS `renamex_np` and `RENAME_NOREPLACE` for Linux `renameat2`; see the [macOS renameatx_np manual](https://www.unix.com/man-page/mojave/2/renameatx_np/) and [Linux rename(2) manual](https://man7.org/linux/man-pages/man2/rename.2.html). Unsupported platforms fail before publication.

Verification on 2027-01-01: `PYTHONPATH=tests:. PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -q` passed 482 tests (6 skipped). The focused export/bundle/replay suite passed 14 tests after the final fixture update. `npm ci --ignore-scripts`, `npm run build`, and `node --test tests/web/*.test.mjs` passed (21 tests); `git diff --check` passed. `npm run test:replay-browser` built successfully but could not launch because Playwright Chromium is absent; its native camera selection case remains TODO. These checks do not validate an actual host recording.
