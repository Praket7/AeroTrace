# Texture scale and UV audit (AT-064)

**Status: fixture only; scene acceptance remains open.** The courtyard is a solid-color box blockout, and the AT-063 study maps have not been attached to its surfaces. Consequently there are no actual scene UVs or texture repeat settings to validate. This audit tests a proposed mapping and makes the missing integration explicit; it does not establish physical material scale or renderer behavior.

## Proposed mapping and evidence

World coordinates are metres, +X east, +Y north, +Z up. Each tile represents 1 × 1 m, or 128 pixels/m for the 128 × 128 study maps. This is the proposed scale in the swatch manifest, not a measured grain size. The fixture projects the existing base-color maps onto ideal planes with nearest-neighbor sampling and no illumination, roughness, normal maps, mipmaps or shadows. Its images are simulated CPU projections, not Gazebo, browser, policy-camera or physical captures.

| Surface | Plane origin (m) | +U / +V world directions | Extent (m) | Eye → target (m) | Evidence |
| --- | --- | --- | --- | --- | --- |
| Courtyard concrete | (-16, -15, 0) | +X / +Y | 36 × 30 | (8, -7, 1.5) → (8, 0, 0) | [checker](../scene/fixtures/texture-audit/concrete-checker.png), [material](../scene/fixtures/texture-audit/concrete-material.png) |
| Service-lane asphalt | (-20, -15, 0) | +X / +Y | 4 × 30 | (-18, -14, 1.5) → (-18, -5, 0) | [checker](../scene/fixtures/texture-audit/asphalt-checker.png), [material](../scene/fixtures/texture-audit/asphalt-material.png) |
| South facade study | (-6, 6, 0) | +X / +Z | 12 × 4 | (-5, -2, 2) → (0, 6, 2) | [checker](../scene/fixtures/texture-audit/facade-checker.png), [material](../scene/fixtures/texture-audit/facade-material.png) |

The concrete rectangle follows the manifest's broad courtyard bounds and overlaps its gravel border; it is an isolated audit plane, not a claim about visible ground-region boundaries. The facade is a proposed concrete study, not a material already assigned to the building. Camera vertical field of view is 50 degrees, image size 800 × 450. The red stripe points +U and the blue stripe +V in the [original checker tile](../scene/fixtures/texture-audit/orientation-tile.png); each checker is 0.25 m across. Fixture image rows are inverted for +V upward. Mapping tests confirm a one-metre displacement gives one UV unit in each specified direction. The [glTF specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#textures) defines texture coordinates, image orientation and sampler wrapping; exports must explicitly account for the target convention rather than assuming this fixture's row mapping applies unchanged.

The grazing stills show fine, fairly uniform variation; no strong large motifs stand out at this image scale. They do show distant high-frequency sampling noise, particularly on the ground. Nearest-neighbor projection does not model mipmapping or anisotropic filtering, so it cannot predict renderer shimmer or certify the absence of repetition. The facade checker demonstrates the intended +X/+Z orientation in the fixture, but does not validate a mesh unwrap or tangent-space normal orientation. Base-color maps alone do not establish material response or shadow quality.

## Reproduction and next gate

On 2027-01-01 07:57 UTC, `python3 -m unittest discover -s tests -p 'test_texture_audit.py' -v` passed two tests; `python3 scripts/build_material_swatches.py --check` and `python3 scripts/build_scene.py --check` passed. Regenerate images with `python3 scripts/texture_audit.py` (NumPy and Pillow required). The checker and projection code are original repository assets under its MIT license; study map provenance is in [material swatches](material-swatches.md).

Next attach the maps to actual courtyard assets with explicit per-face UVs and repeat settings, verify checker scale and orientation in both Gazebo and the browser, then capture near and grazing views while moving the camera. Test normal direction with directional lights, filtering, seams, shadows and material response. Record actual renderer versions, settings and any remaining defects. The earlier AT-063 renderer-comparison finding remains unresolved; this fixture does not replace it.
