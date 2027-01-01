# Scene validation evidence

The version 1 courtyard manifest describes unrotated procedural boxes in metres
in its declared world frame. The validator checks their declared extents against
`bounds_m`, verifies asset output paths relative to the repository root, and
compares the generated SDF model pose and visual and collision box dimensions
with the manifest. A collider is expected to match the visual box exactly for
this scene's current generator. Unsupported SDF model structures or pose attributes are reported as errors;
the command is scoped to the generated box format. This is a consistency check, not a physics
contact test, a measurement of real-world scale, or a general mesh validator.

Observer view clipping is checked only when a view declares `clip_m` as
`[near, far]` in metres: the eye-to-target distance must lie strictly between
the planes. This checks the target point, not every object in the frustum.
SDFormat specifies camera near and far clip distances and box dimensions in
its [sensor](https://sdformat.org/spec/1.12/sensor/) and
[geometry](https://sdformat.org/spec/1.12/geometry/) specifications. These
observer view values are not assertions about the policy sensor camera.

On 2027-01-01, `python3 scripts/validate_scene.py` returned 0 errors and five
warnings: the canonical observer views do not declare clipping planes. Add
renderer-backed planes to the canonical manifest and connect them to the
observer before treating those checks as coverage of the rendered camera.
`python3 -m unittest tests.test_scene_validation tests.test_scene` passed 18
tests. No renderer or simulator was exercised by these checks.
