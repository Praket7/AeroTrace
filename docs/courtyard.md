# Industrial courtyard blockout

This is a **simulated, unrendered blockout**, not a visually accepted scene or a physically validated environment. `scene/manifests/courtyard.json` is the single source for boxes, colors, collision flags and five observer eye/target pairs. Run `python3 scripts/build_scene.py` after changes; `--check` verifies the checked-in SDF is current. `gz sim scene/worlds/courtyard.sdf` is the intended manual inspection entry point; a successful launch has not been established here. The manifest is also available to a future browser renderer; no browser output exists yet.

The frame is right-handed, +X east, +Y north, +Z up, in metres. Boxes use centre positions and axis-aligned dimensions. The 80 × 60 m ground has its top at z=0; the 12 × 8 × 4 m building has its footprint centred at (0, 10); the 2.5 m pad is centred at (8, 0), with its asymmetric mark towards +Y. Perimeter walls are closed: this is a static visual/physics blockout, not an approved flight corridor. Check the actual vehicle, clearance and mission path before any flight. Surface paint and facade details are visual-only; their underlying ground or building provides collision. Every collision-bearing box has identical visual and collision bounds. Thin overlays have deliberate z offsets. Box overlap at building and roof details is intentional; no collision or flight test has been run.

## Asset provenance and build

All scene geometry is original procedural box geometry authored in this repository under its MIT license; there are no downloaded meshes or textures. The manifest records the author, source, license, redistribution permission, output and modifications. A source URL, retrieval date and source-file hash do not apply to this original geometry. License validation currently accepts only the declared MIT assets; adding external assets requires extending the provenance validation and recording the original file, URL, author, license, retrieval date, hash and modification history. The generated SDF is reproducible and checked against the manifest. Hash the manifest and generated world for an experiment; a hash changes when scene content changes.

The SDF uses separate visual and collision elements with a common model pose. SDFormat documents [centred box geometry and separate visual and collision shapes](https://sdformat.org/tutorials/specification/spec_shapes/1.4/); Gazebo documents [SDF worlds and directional lights](https://gazebosim.org/docs/harmonic/sdf_worlds/). The SDF parser check is not a rendering or physics test.

## Evidence and remaining acceptance

Checks run on 2026-12-31 (local date):

- `python3 -m unittest discover -s tests -v`: 18 tests passed, including four scene tests. Expected failure messages in preflight unit-test output are mocked negative cases, not live checks.
- `python3 scripts/build_scene.py --check`: passed.
- `gz sdf -k scene/worlds/courtyard.sdf`: `Valid.`
- SHA-256: manifest `945e75972e38859fd2b4c1630f11a4b349972ca47a6f121c478b132978667324`; world `c2ae316c6791bb7ff7443fc1549dd158a7cbe057d92978fb3492eb53ed04d873`.

The automated camera check only verifies the downward pose and analytical pad containment in a hypothetical 90° square field of view; it is not a sensor configuration or observed image. Other views are finite eye/target authoring poses, not calibrated camera transforms. No screenshots, actual policy frames, render comparisons, material calibration, physics contacts, clearance tests, viewing-distance limits or motion checks have been captured. The scene lacks realistic facade depth, conduits, drains, texture variation, weathering, detailed props and the reference board's visual richness. Complete those details and inspect all five actual renderer views, including the sensor and browser when available, before claiming the PRD scene gate. This increment establishes structure and static geometry only.
