# Deterministic synthetic fixture bundle

`tests/fixtures/synthetic_run` is a small hand-authored run, distributed under the repository MIT license. Every byte is original to this repository; there are no third-party assets or source URLs. It is synthetic test data, not a simulator recording, a physical flight, or evidence of a policy execution. The manifest creation timestamp is the actual fixture creation time; the nanosecond timestamps are invented scenario coordinates, not wall-clock measurements. No random generator is used; the seed is recorded only as fixture metadata. The scene file is a minimal textual definition, and its exact bytes are hashed in the manifest.

The bundle inventory uses the existing [directory bundle contract](bundle-integrity.md). Its telemetry is the existing [JSON Lines recording format](telemetry-stream.md), with two poses and a touchdown event on one synthetic clock. Positions are metres in world ENU, body axes are FLU, and identity quaternions use xyzw order. The 2 × 2 mono8 camera image is four hand-authored bytes in row-major order, with a two-byte row stride. It is labeled as a synthetic policy-input fixture; no policy consumed it. No clock alignment or arrival times are claimed.

The regression decodes the importer's verified byte snapshot with the existing telemetry reader, repeats the import and decoding, checks scene and camera references, and independently checks these known outcomes:

- Initial horizontal distance from the origin: 5 m, calculated as `hypot(3, 4)`.
- Horizontal distance at the touchdown pose: 0 m.
- Time from first pose to touchdown event: 1 s, calculated from synthetic nanoseconds.
- Camera pixel values in row order: 0, 64, 128, 255.

These are fixture-specific definitions, not a general landing metric implementation. The touchdown pose and event are hand-authored at the same timestamp. Repeated decoding establishes the expected behavior for this fixture, not deterministic simulation, full artifact schema and cross-reference validation, a frame-store round trip, or replay integration. The inventory detects changed bytes relative to its hashes but does not authenticate the bundle. Future work should map actual telemetry and frame-store artifacts through the shared adapter, validate their cross-references, and demonstrate a recorded run through replay; this fixture does not close P0-08 or P0-09.

Evidence, 2027-01-01 06:53 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_synthetic_bundle_fixture.py' -v` passed one test. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests` passed 100 tests; printed preflight failures are expected negative-test output. The JSON format and hash decisions use the primary sources already cited in the linked contract documents.
