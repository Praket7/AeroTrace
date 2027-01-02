# Industrial courtyard blockout

This is a **simulated blockout**, not a visually accepted scene or a physically validated environment. `scene/manifests/courtyard.json` is the single source for boxes, colors, collision flags and five observer eye/target pairs. Run `python3 scripts/build_scene.py` after changes; `--check` verifies the checked-in SDF and browser scene data are current. The Three.js observer in `web/index.html` can load the five authored reference camera poses; its scene and vehicle pose are synthetic. `gz sim scene/worlds/courtyard.sdf` is the intended native inspection entry point; a successful launch has not been established here.

The frame is right-handed, +X east, +Y north, +Z up, in metres. Boxes use centre positions and axis-aligned dimensions. The 80 × 60 m ground has its top at z=0; the 12 × 8 × 4 m building has its footprint centred at (0, 10); the 2.5 m pad is centred at (8, 0), with its asymmetric mark towards +Y. Perimeter walls are closed: this is a static visual/physics blockout, not an approved flight corridor. Check the actual vehicle, clearance and mission path before any flight. Surface paint and facade details are visual-only; their underlying ground or building provides collision. Every collision-bearing box has identical visual and collision bounds. Thin overlays have deliberate z offsets. Box overlap at building and roof details is intentional; no collision or flight test has been run.

## Reference material inventory

`scene/reference-materials/manifest.json` catalogs the three Poly Haven 1K texture sets and the derived weathering raster, including checked-in dimensions, byte counts, output SHA-256 hashes, source URLs, processing and reference repeat estimates. Poly Haven states that its assets are CC0 and may be redistributed ([license](https://polyhaven.com/en/license)); the source entries are [Concrete Floor](https://polyhaven.com/a/concrete_floor), [Concrete](https://polyhaven.com/a/concrete), and [Asphalt 01](https://polyhaven.com/a/asphalt_01). Repeat estimates are derived from Poly Haven's displayed 1K texel density; they are reference values, not measured or assigned UVs. The derived weathering image has no declared physical UV span. These materials are reference assets and are not referenced by `scene/worlds/courtyard.sdf`, which remains original procedural geometry with flat colors. The three generated boards in `docs/visual-references/` still have unresolved license and redistribution status; no substitute is included because no verified replacement was selected.

Focused evidence: `python3 -m unittest discover -s tests -p test_texture_audit.py -v` checks each material file's dimensions, size and digest against the inventory. This does not verify license claims independently or prove rendered material appearance. The official Poly Haven license and asset pages above establish the recorded CC0 terms and source texel densities.

## Asset provenance and build

All scene geometry is original procedural box geometry authored in this repository under its MIT license; there are no downloaded meshes or textures. The manifest records the author, source, license, redistribution permission, output and modifications. A source URL, retrieval date and source-file hash do not apply to this original geometry. License validation currently accepts only the declared MIT assets; adding external assets requires extending the provenance validation and recording the original file, URL, author, license, retrieval date, hash and modification history. The generated SDF is reproducible and checked against the manifest. Hash the manifest and generated world for an experiment; a hash changes when scene content changes.

The SDF uses separate visual and collision elements with a common model pose. SDFormat documents [centred box geometry and separate visual and collision shapes](https://sdformat.org/tutorials/specification/spec_shapes/1.4/); Gazebo documents [SDF worlds and directional lights](https://gazebosim.org/docs/harmonic/sdf_worlds/). The SDF parser check is not a rendering or physics test.

## Native Gazebo scene fixture (AT-128)

The canonical manifest generates a Gazebo Harmonic world at SDF 1.8, with the complete courtyard represented by original procedural boxes. There are no external mesh or texture references to resolve. The manifest declares metres, origin `[0, 0, 0]`, and a right-handed +X east, +Y north, +Z up world frame. It also declares one static scene-validation camera, mounted at `(0, -24, 7)` m with a downward 0.28 rad pitch. The sensor publishes 640 × 480 `R8G8B8` images at 5 Hz on `/courtyard/validation_camera/image`; its clipping planes are 0.1 m and 100 m. This fixed scene fixture is not a vehicle-mounted camera or a policy input. Gazebo's [Harmonic sensor guide](https://gazebosim.org/docs/harmonic/sensors/) documents the Sensors system, SDF camera sensor, explicit topic and update rate. Gazebo's [Harmonic feature comparison](https://gazebosim.org/docs/harmonic/comparison/) lists camera support.

Launch with `gz sim scene/worlds/courtyard.sdf`; on a headless server use `gz sim -s scene/worlds/courtyard.sdf`. Once running, check topic presence with `gz topic -l` and inspect an image with `gz topic -e -t /courtyard/validation_camera/image`. The native topic itself is not a policy stream.

The browser scene export includes the same validation-camera parameters and
fixed landmark coordinates as the native manifest. The shared contract is
right-handed world XYZ in metres; SDF camera pose uses roll, pitch and yaw in
radians. `python3 scripts/project_scene_landmarks.py` computes ideal pinhole
pixel locations for fixture landmarks using the declared pose and horizontal
field of view. This is an analytic projection check, not a comparison against
captured pixels. The exported projection is zero-distortion, centered at
(320, 240) px, with fx=fy=554.26 px (derived from 640 px width and 60° HFOV).
The camera uses Gazebo rendering sensors' +X-forward convention, as documented
in the [upstream gz-sensors discussion](https://github.com/gazebosim/gz-sensors/issues/488).
SDFormat documents pose composition and camera field of view
in its [pose specification](https://sdformat.org/tutorials/specification/specify_pose/)
and [sensor specification](https://sdformat.org/spec/1.8/sensor/).

The browser export shares box bounds, colors, frame, camera settings and
landmark positions with the SDF source, but this does not establish rendered
appearance parity: no matching native capture is available, and lighting, tone
mapping, shadows and antialiasing are renderer-dependent. A Gazebo image must
be captured on a working Ogre2 host before measured pixel or visual differences
can be reported.

Evidence recorded 2027-01-01 17:43 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_scene` passed 15 tests, including generated SDF/browser bound parity and five analytic camera landmark projections; `python3 scripts/build_scene.py --check` passed; `gz sdf -k scene/worlds/courtyard.sdf` reported `Valid.` The projection command reported all five landmarks inside the 640 × 480 image at depths 23.793–37.349 m. These are computed expectations only. The previously recorded Ogre2 initialization crash and empty topic listing mean no actual simulator observation is available to test; runtime image capture and rendered browser/native visual differences remain open.

Evidence recorded 2027-01-01 15:58 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_scene tests.test_scene_validation` passed 20 tests; `python3 scripts/build_scene.py --check` passed; `python3 scripts/validate_scene.py` returned 0 errors and five existing observer-view clipping warnings; and `gz sdf -k scene/worlds/courtyard.sdf` reported `Valid.` The runtime attempt `gz sim -s --iterations 1 scene/worlds/courtyard.sdf` exited with signal 11 in Gazebo's Ogre2/OpenGL render-engine plugin initialization on this host, before a server could publish topics. A subsequent `gz topic -l` returned an empty listing. Therefore scene parsing and generated sensor configuration are verified, but native runtime loading, image delivery and camera-topic presence remain unverified. The supported project profile is macOS 15 Sequoia arm64 with Gazebo Harmonic; this host has previously been inventoried outside that OS target in [compatibility findings](compatibility.md).

## Evidence and remaining acceptance

The browser observer's “Reference view” selector applies the exact eye, target
and up vectors from `scene/manifests/courtyard.json`, so the five authored
angles can be revisited for visual comparisons. This is a reproducible camera
selection aid, not saved visual-regression evidence: renderer version, browser,
GPU, viewport, quality preset and image still need to be recorded with each
capture. No screenshot from this increment is claimed as observed unless a
browser capture is produced and reviewed. Native Gazebo and policy-camera
captures remain separate acceptance work.

Evidence recorded 2027-01-01: `node tests/browser/observer-quality.mjs` passed,
including world-up and invalid-pose checks; `node --check web/observer.mjs`,
`python3 scripts/validate_reference_views.py`, and
`python3 scripts/build_scene.py --check` passed. `npm run build` stopped at the
asset preflight because the checkout has no `node_modules/three` files (four
declared build inputs are absent). A real browser screenshot was therefore not
captured; no visual legibility, material response, shadow or performance claim
is made. Install the lockfile-pinned dependencies and capture each named view
at a fixed viewport/preset to complete rendered visual regression evidence.

Checks run on 2026-12-31 (local date):

- `python3 -m unittest discover -s tests -v`: 18 tests passed, including four scene tests. Expected failure messages in preflight unit-test output are mocked negative cases, not live checks.
- `python3 scripts/build_scene.py --check`: passed.
- `gz sdf -k scene/worlds/courtyard.sdf`: `Valid.`
- SHA-256: manifest `945e75972e38859fd2b4c1630f11a4b349972ca47a6f121c478b132978667324`; world `c2ae316c6791bb7ff7443fc1549dd158a7cbe057d92978fb3492eb53ed04d873`.

The automated camera check only verifies the downward pose and analytical pad containment in a hypothetical 90° square field of view; it is not a sensor configuration or observed image. Other views are finite eye/target authoring poses, not calibrated camera transforms. No screenshots, actual policy frames, render comparisons, material calibration, physics contacts, clearance tests, viewing-distance limits or motion checks have been captured. The scene lacks realistic facade depth, conduits, drains, texture variation, weathering, detailed props and the reference board's visual richness. Complete those details and inspect all five actual renderer views, including the sensor and browser when available, before claiming the PRD scene gate. This increment establishes structure and static geometry only.

## Canonical blockout contract (AT-001)

The manifest declares the local origin as `[0, 0, 0]` m at the ground reference surface and the right-handed east/north/up axes above. Its axis-aligned authoring bounds are `[-40, -30, -0.2]` to `[40, 30, 6]` m, inclusive. They enclose the modeled boxes; they are not a safe flight volume or a claim about unmodeled space. Each object ID identifies the corresponding SDF model and is tracked in `scene/manifests/courtyard-object-ids.json`; intentional ID changes require reviewing and updating that baseline and downstream consumers. IDs are unique within this scene.

Each box has a `visual_ref` to its procedural asset and a `collision_ref` to the same asset, or explicit `null` for visual-only geometry. The current generator supports only this shared box geometry, not arbitrary mesh references or independent collision shapes. Center and size determine its axis-aligned bounds. Validation rejects duplicate object IDs, invalid or non-finite bounds, boxes outside the declared bounds, and inconsistent references. The SDFormat box and visual/collision documentation linked above supports the centered geometry and separate representation used here. This contract does not establish browser consistency, collision clearance, actual rendering, or physics validation.

Evidence recorded 2027-01-01 00:06 EST: `python3 -m unittest discover -s tests -v` passed 21 tests, including duplicate-ID, bounds, reference, stable-ID and generated-geometry checks; the preflight tests print expected simulated failure messages. `python3 scripts/build_scene.py --check` passed and the existing SDF remained unchanged. Next, consumers must use this contract and verify renderer consistency and flight clearance as described above.

## Pad and approach fixture (AT-002)

The existing pad is a 2.5 × 2.5 m dark square centered at (8, 0), with its top at z=0.020 m. Four light border strips are 0.12 m wide; the 0.2 × 0.5 m orientation strip is centered at (8, 0.7) m, toward +Y (north), breaking 180-degree rotational symmetry. These are original visual-only boxes, not landing certification markings. Their placement and containment are tested; they do not establish detection performance.

`scene/fixtures/pad-views.json` specifies two observer eye/target pairs: a clear approach at (4, −7, 1.5) m, and a view at (8, −18, 1.44) m partially blocked by the south wall. These are static viewing poses, not a safe trajectory. A segment-versus-axis-aligned-box test samples 121 points on the pad surface against all collision-bearing boxes: all 121 have unobstructed lines of sight from the clear eye; 44 do from the occluded eye. This checks geometric occlusion only, not an observer field of view, pixel coverage, lighting, or rendered visibility.

The same fixture declares a hypothetical distortion-free square pinhole camera with a 90° horizontal and vertical field of view, optical axis along −Z and image axes aligned with world X and Y. Its proposed start (6, −0.8, 4) m and goal (8, 0, 3) m contain all four pad corners in this model; a farther example at (2, −0.8, 4) m does not. For each axis the test compares corner offset to `(eye_z - pad_surface_z) * tan(FOV/2)`. This is a projection assumption, not a configured or calibrated sensor; [OpenCV's camera model documentation](https://docs.opencv.org/4.13.0/d9/d0c/group__calib3d.html) describes pinhole projection and its camera-frame and intrinsic parameters. Actual mount, intrinsics, clipping, distortion, occlusion and projected corners must be verified from simulator sensor images before a policy-visibility claim. Observer poses are not policy inputs.

Evidence recorded 2027-01-01 00:17 EST: `python3 -m unittest discover -s tests -v` passed 24 tests; preflight tests print expected mocked failure messages. `python3 scripts/build_scene.py --check` passed. No rendered images, flight clearance, camera calibration, or physical validation were performed. Next capture both observer views and actual sensor frames, validate the real camera transform and intrinsics, and assess the vehicle's clearance before flight.

## Building assembly (AT-003)

The south facade faces −Y. The collision-bearing 12 × 8 × 4 m outer envelope is now assembled from a main box and three front-wall boxes, leaving a 1.6 m wide × 2.2 m high opening in the 0.30 m deep front wall. The door face is recessed behind the y=6 m facade plane; jambs, a ground-level threshold and a door-mounted handle articulate the opening. Four collision-bearing roof-lip boxes enclose the roof edge. Two visual-only, square-section conduit runs have horizontal elbows and wall-contacting clamps. They are simplified original box geometry; they are not round pipe, a downspout, or a complete utility installation. The main box still closes the back of the recess, and no interior is modeled. Visual-only hardware shares the shell's collision envelope and does not independently collide.

[Facade projection](../scene/fixtures/facade-projection.png) is a diagnostic ray-cast of the manifest boxes from the existing facade eye (−8, −2, 3) m toward (0, 6, 1.5) m, with an assumed horizontal field of view of approximately 70°. `python3 scripts/facade_projection.py` regenerates it using NumPy and Pillow. It is an illustrative flat-color geometric fixture, not Gazebo, browser, or policy-camera output; it has no lighting or shadows. Inspection shows the door, threshold, roof lip, two conduit runs and clamps in the silhouette; the oblique view reveals only one jamb clearly, and the simplified elbows lack rounded bends. The image cannot establish material quality, shadow behavior, or absence of defects in an actual renderer. The scene gate and the five rendered viewpoints remain open.

Evidence recorded 2027-01-01 00:26 EST: `python3 -m unittest discover -s tests -v` passed 25 tests, including opening depth, threshold and attachment checks; preflight negative cases print expected failure messages. `python3 scripts/build_scene.py --check` passed and `gz sdf -k scene/worlds/courtyard.sdf` reported `Valid.` The facade image was generated and inspected. No rendered screenshot, physics contact, flight-clearance or physical validation was performed. Next inspect the actual Gazebo facade and other required views, and refine joints, hinges, drainage and rooftop details as separate work.

## Ground regions (AT-004 increment)

The ground remains a single collision-bearing box with its top at z=0 m. Visual-only concrete occupies x=[−16, 20], y=[−15, 15] m; asphalt occupies x=[−20, −16], y=[−15, 15] m; a visual gravel overlay occupies x=[16, 20], y=[−15, 15] m. All coordinates use the world frame. Concrete and asphalt tops are at z=0.006 m and the gravel top is at z=0.010 m. The pad starts at z=0.008 m, above concrete; paint tops are above the pad. The region bounds and material detail scales are declared in the manifest and the generator rejects mismatches. SDFormat's [visual and collision documentation](https://sdformat.org/tutorials/specification/spec_shapes/1.4/) describes the independent shapes used for this layering.

This is a **partial, unrendered fixture**: existing 4 m-spaced concrete joints and sparse original box details (0.35 m asphalt flecks, 0.12 m gravel stones) provide metric-sized cues, but these are not tiled textures and do not meet the requested metric texture-scale finish. The sparse geometry has regular patterns and is not a substitute for renderer-reviewed material variation. No external texture assets are included. A real texture/UV workflow with licensed material maps, renderer inspection, drainage and joint refinement remain. Paint layer checks establish geometry, not absence of z-fighting in a renderer. The prior AT-003 roof-lip connection review remains unresolved and is outside this ground increment.

Evidence recorded 2027-01-01 00:33 EST: `python3 -m unittest discover -s tests -v` passed 26 tests; preflight failure messages are expected mocked negative cases. `python3 scripts/build_scene.py --check` passed; `gz sdf -k scene/worlds/courtyard.sdf` reported `Valid.` No rendered views or physics validation were performed.

### Boundary and prop roles

The four existing perimeter wall IDs and four cabinet IDs remain stable; `bollard_0` and `bollard_1` are additional 0.2 × 0.2 × 1.0 m box approximations. Every object now declares `collision_role` as `obstacle` or `decorative_only`, consistent with its collision flag and reference. The SDF uses the object ID as the model name. Run `python3 scripts/build_scene.py --debug-report /tmp/aerotrace-roles.html` to produce a visible, ID-labelled inventory of all roles. This diagnostic is not an in-scene debug overlay; identifying decorative objects directly in a renderer remains work to do. Box visual and collision shapes follow the [SDFormat shape specification](https://sdformat.org/tutorials/specification/spec_shapes/1.4/).

The authoring-only clearance fixture spans x=[5,9], y=[−2,1], z=[2,5] m in the declared world frame. Validation checks closed axis-aligned bounds of every scene box, including decoration, against this volume; touching counts as intersection. This is a geometric fixture, not the swept volume of a pinned vehicle, a safe flight envelope, or evidence of physics contacts. It does not cover the space below z=2 m or outside the fixture. The former roof-lip concern now has analytic footprint regression coverage (AT-156); its rendered appearance remains uninspected. Missing metric ground textures remain unresolved.

### Courtyard geometry audit (AT-156)

The canonical manifest and generated SDF use center-positioned axis-aligned boxes in metres. The scene validator compares each SDF model pose and visual size with its manifest entry, then compares each collision count and box size with the visual shape. This reports no visual/collision bounds discrepancies for the current authored boxes; equality here is an exported-data check, not a physics-engine contact or rendered-silhouette measurement. The shape contract follows the [SDFormat box and shape specification](https://sdformat.org/tutorials/specification/spec_shapes/1.4/).

Targeted regressions now check all four roof lips overlap the roof slab footprint and extend above its top, and that both rooftop units remain within the slab footprint with their bottoms within 0.01 m of its top. The authored roof top is z=4.16 m and the rooftop-unit bottoms are z=4.155 m, a 0.005 m overlap. Representative decorative overlays (door, pad markings, gravel border, a joint and asphalt fleck) are checked as `decorative_only` with no generated SDF collision element. The broader clearance fixture still validates closed-box intersection against x=[5,9], y=[−2,1], z=[2,5] m; this is not a vehicle-specific envelope.

Evidence recorded 2027-01-01 18:23 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q tests.test_scene tests.test_scene_validation` passed 24 tests; `python3 scripts/build_scene.py --check` passed; `python3 scripts/validate_scene.py` reported 0 errors and 5 warnings because the authoring views omit clipping distances; `gz sdf -k scene/worlds/courtyard.sdf` reported `Valid.` These checks establish analytic box dimensions, clearance-fixture behavior, and exported visual/collision parity only. No native rendered inspection, physics contacts, pinned-vehicle swept clearance, or physical validation was performed.

Evidence recorded 2027-01-01 00:40 EST: `python3 -m unittest discover -s tests -v` passed 27 tests (including expected mocked preflight failure output); `python3 scripts/build_scene.py --check` passed; `python3 scripts/build_scene.py --debug-report /private/tmp/aerotrace-roles.html` generated the diagnostic inventory. Next add renderer-visible role markings, inspect the scene, and validate clearance against the selected vehicle and mission.

## Observer drone fixture (AT-006)

The original MIT-licensed [observer OBJ](../scene/observer/x500-observer.obj) and its [metadata](../scene/observer/x500-observer.json) provide a static, visual-only quadrotor in metres. The origin is the X500 `base_link` pivot, with +X forward, +Y left and +Z up. Named rotor objects have individual pivot positions in metadata; OBJ vertex coordinates themselves remain in the common body frame, so a viewer must translate vertices to and from each pivot to animate them. The asset has no collision geometry or sensor and is not yet connected to an observer application.

The rotor centers (±0.174, ±0.174, 0.06) m and 0.279230769 m blade length match the rotor link centers and **collision-box length**, respectively, in the [PX4 X500 base model at the pinned submodule commit](https://github.com/PX4/PX4-gazebo-models/blob/e05f4312d3f28aa621157610584a4870406cb6d3/models/x500_base/model.sdf). The [PX4 v1.16.0 submodule reference](https://github.com/PX4/PX4-Autopilot/tree/v1.16.0/Tools/simulation/gz) pins that commit. The body, arms, motors and downward camera housing are original box approximations, not copies of the PX4 meshes; their precise silhouettes and camera housing placement are illustrative. The [pinned camera variant](https://github.com/PX4/PX4-gazebo-models/blob/e05f4312d3f28aa621157610584a4870406cb6d3/models/x500_mono_cam/model.sdf) includes a camera, but the illustrative housing does not establish its sensor transform. Static mesh bounds are x=[−0.313615385, 0.313615385], y=[−0.194, 0.194], z=[−0.076, 0.0615] m; rotating the blades changes the XY bounds. These bounds are not a swept-volume or clearance guarantee.

Evidence recorded 2027-01-01 00:48 EST: `python3 -m unittest discover -s tests -v` passed 28 tests, including generated vertex bounds, rotor pivots and camera attachment; preflight negative cases print expected mocked failures. `python3 scripts/build_observer.py --check` and `python3 scripts/build_scene.py --check` passed; `gz sdf -k scene/worlds/courtyard.sdf` reported `Valid.` No renderer inspection, simulator pose alignment, actual sensor mount calibration, vehicle clearance or physical validation was performed. Next integrate the asset with the observer, verify base-link pose and rotor rotations in a renderer, and compare the housing with the actual sensor transform. Existing ground-texture and roof-lip limitations remain open.

## Asset provenance inventory (AT-007)

`scene/manifests/asset-provenance.json` inventories shipped visual files in `scene` and `docs/visual-references` with the extensions listed in `scripts/validate_assets.py`. Run `python3 scripts/validate_assets.py` to detect unrecorded files, stale SHA-256 digests, missing source information, units or rights, and duplicate or missing files. A nonzero exit means the inventory needs attention. The validator accepts MIT only; introducing another license requires review and an explicit validator update. URL syntax and declared rights are checked, not their legal accuracy or URL availability. A source URL is explicitly inapplicable for repository-generated geometry and generated concepts, which have no recorded external source file. Hashes identify shipped outputs, not the absent original generation inputs. [NIST's Secure Hash Standard](https://csrc.nist.gov/pubs/fips/180-4/upd1/final) specifies SHA-256 for detecting changed content; a digest does not establish authorship or rights.

The three generated concept boards have no documented license or redistribution permission. The validator flags both fields for each image; resolve their terms or remove/replace the images before a release. The records do not establish rights merely by documenting the gap. The inventory covers the listed visual formats and roots, not arbitrary future asset formats or files elsewhere; update those boundaries when adding assets. The X500 geometry references PX4 dimensions as documented above but does not include the external source mesh.

Evidence recorded 2027-01-01 00:55 EST: `python3 -m unittest discover -s tests -v` passed 32 tests, including missing records and fields, changed content, invalid URLs and duplicate records. Preflight negative cases print expected mocked failures. `python3 scripts/build_scene.py --check` and `python3 scripts/build_observer.py --check` passed. `python3 scripts/validate_assets.py` reported six expected unresolved rights findings for the three concept boards and exited nonzero. No legal review or renderer inspection was performed. Next establish the concept boards' license and redistribution status, or replace them with assets with documented rights.


## Browser and Gazebo scene transforms (AT-008)

`python3 scripts/build_scene.py` generates both the SDF and [browser scene data](../web/public/scenes/courtyard.json) from the same manifest; `--check` detects a stale or missing output. The browser data contains IDs, colors, full box dimensions and box centers in metres, with no axis conversion: +X east, +Y north, +Z up. Each box is centered on its local origin, has identity rotation and unit scale, and its center is expressed directly in the world frame. Consumers must honor that convention and avoid applying a second axis conversion. For example, [Three.js documents](https://threejs.org/docs/pages/Object3D.html) a default +Y up vector affecting orientation operations such as `lookAt`; a Z-up consumer must explicitly configure its camera and relevant orientation operations. Merely setting an up vector does not transform existing coordinates.

The SDF model pose gives the world-space center with zero roll, pitch and yaw, while link and visual have no additional pose. [SDFormat's pose documentation](https://sdformat.org/tutorials/specification/specify_pose/) specifies metre translations and radian rotations, and its [world documentation](https://sdformat.org/tutorials/specification/spec_world/1.4/) defines direct child model poses relative to the world. The fixture [scene-landmarks.json](../scene/fixtures/scene-landmarks.json) fixes five local and world points on the pad, orientation mark, building, door and bollard. The test reads both generated artifacts, checks every box's world bounds and each landmark against the fixed expected coordinates to 1e-9 m, and rejects unexpected nested visual/link poses or model rotation. This is a numerical comparison of exported data, not a Gazebo or browser rendering. Only axis-aligned boxes are supported; rotated objects, nested transforms, meshes, material and lighting equivalence, projected marker corners and actual renderer integration require separate work.

Evidence recorded 2027-01-01 01:01 EST: `python3 -m unittest discover -s tests -v` passed 33 tests, including the export comparison; preflight negative cases print expected mocked failures. `python3 scripts/build_scene.py --check` passed. No renderer, simulator, camera or physical validation was performed. Next connect a browser renderer and compare matched rendered landmark projections and materials against Gazebo.

## Separate calibration target (AT-009)

The original, MIT-licensed procedural [calibration fixture](../scene/calibration/target.json) and [SDF world](../scene/calibration/target.sdf) are independent of the public courtyard. The visual-only target is a 4 × 3 checkerboard of 0.25 m squares, centered at world X=Y=0, with its surface at Z=0.01 m. The red cross marks the world origin in XY; its surface is above the target plane. The ordered points are the **outer** board corners, starting at (−X,+Y) and proceeding clockwise as seen from +Z with +Y up. They are not the internal checker intersections expected by some calibration detectors. The checker pattern alone is symmetric under a half-turn, so use the declared world pose to identify corner identities; it is not an independently identifiable fiducial.

Two downward-facing reference poses describe ideal optical axes in the world frame, including a 180-degree yaw. The 640 × 480 fixture uses fx=fy=320 px, principal point (320,240) px, and zero distortion. Pixel coordinates have +u right and +v down. These are synthetic parameters, not a measured camera or a configured Gazebo sensor. The projection follows the distortion-free pinhole equations in [OpenCV's camera calibration documentation](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html). The poses are data, not camera sensors embedded in the SDF.

Reproduce with `python3 scripts/build_calibration.py`; verify the generated world with `python3 scripts/build_calibration.py --check`. `python3 -m unittest discover -s tests -v` passed 35 tests, including geometric square bounds, corner order, orthonormal right-handed camera bases, and the two ordered ideal projections. `python3 scripts/build_scene.py --check` also passed, confirming courtyard outputs remain current. Preflight test output includes expected mocked failure messages.

This is an authored geometry and analytic projection fixture, not a rendered image or physical calibration. Next, configure a supported simulator camera at these poses, capture its images and compare observed corners and residuals with appropriate uncertainty; verify camera mounting and distortion independently. Renderer lighting, origin-marker visibility, and measured camera behavior have not been validated here.

## Reference view specifications (AT-010)

The [reference view manifest](../scene/manifests/reference-views.json) resolves the five named compositions to the existing courtyard camera positions and targets. Positions are in metres in the scene's right-handed Z-up frame. Each entry supplies an image-up vector, including an explicit +Y image-up for the vertical pad view; a camera implementation must orthogonalize it against the viewing direction. The shared perspective image size, vertical field of view and clipping distances are proposed capture settings, not measured camera intrinsics. Lighting, exposure, shadows and color output remain renderer-dependent placeholders: record exact engine versions and resolved settings with future captures before claiming repeatability across runs or engines.

`python3 scripts/validate_reference_views.py` checks that all five references resolve uniquely, match the scene identity and frame, have finite nondegenerate camera orientations, and specify valid projection settings. `python3 -m unittest discover -s tests -v` passed 39 tests, including negative reference and camera cases; `python3 scripts/build_scene.py --check` confirmed the generated scene exports are current. The preflight test output includes expected mocked failure messages. These are analytic checks, not screenshots or visibility, shadow, material, sensor, motion, or physical validation. The shadow view is a candidate: its actual contrast must be assessed in a renderer. The existing facade diagnostic is not a Gazebo or browser capture. Next capture each view in the supported renderers, record resolved settings and differences, then inspect full-resolution images and motion against PRD sections 17 and 26; no such visual acceptance is claimed here.

## Localized wear study (AT-065, partial)

Five original visual-only box overlays add small dark interruptions to the south and west pad paint edges and two subtle scuffs on the door threshold, plausible contact surfaces. Coordinates are in the courtyard world frame in metres. They are flat-color geometric approximations, not chipped paint textures, and have no collision. Their upper surfaces sit above the underlying surfaces; renderer inspection is needed to assess visible separation, shadows and flicker. The marker's orientation strip is untouched. The existing [SDFormat shape documentation](https://sdformat.org/tutorials/specification/spec_shapes/1.4/) describes the separate visual and collision geometry used for these overlays.

The courtyard concept image was inspected: its pad marking remains legible, with localized edge irregularities and weathering subordinate to the scene. This is art direction, not an image of these modifications. No actual reference-camera render of the changed courtyard was captured, so legibility, apparent scale and wear quality are **not accepted**. A server-only Gazebo launch attempt printed errors opening logs under the home directory and was stopped; it did not provide a reference view or prove renderer capture impossible. Capture the configured downward pad, low approach and facade views in a renderer, inspect them at full size and in motion, and adjust or replace the box approximations as needed. Actual sensor images and the previous material and UV renderer reviews also remain open.

Evidence recorded 2027-01-01 07:59 UTC: `python3 -m unittest discover -s tests -p 'test_scene.py' -v` passed 10 tests; `python3 -m unittest discover -s tests -p 'test_surface_wear.py' -v` passed one test checking contact-surface containment and visual-only roles; `python3 scripts/build_scene.py --check` passed; `gz sdf -k scene/worlds/courtyard.sdf` reported `Valid.` These checks do not verify renderer appearance or physical wear.

## Seeded scenario preset (AT-080)

Run `python3 -m scripts.scenario_preset --layout courtyard-props-v1 --seed 42 --output-dir /tmp/aerotrace-preset` from the repository root. The versioned layout selects one of four X offsets (−0.3, −0.1, +0.1, +0.3 m) for `cabinet_3`, in the existing +X east, +Y north, +Z up world frame; other objects remain as authored. This deliberately small variation is an unrendered scenario fixture, not a validated flight environment. Unsupported layout names, out-of-range seeds and an incompatible cabinet anchor are rejected. Seeds are unsigned 32-bit integers; different seeds can select the same layout.

The selection uses the first byte of SHA-256 of ASCII `courtyard-props-v1:<decimal seed>` modulo four, with offsets in the order above. The generator validates the resulting scene through the existing export path and writes the manifest, SDF, browser geometry and a JSON report. The report includes SHA-256 of the exact input manifest bytes and each generated scene file; retain the input manifest and generator version as well as the seed to reproduce a result. A changed source manifest can change the outputs under the same seed. Hashes identify bytes rather than renderer behavior or provenance; [NIST specifies SHA-256](https://csrc.nist.gov/pubs/fips/180-4/upd1/final). Outputs are not automatically connected to the simulator, observer, or run recording. Avoid writing into a directory containing files to preserve: the named output files are overwritten.

Evidence recorded 2027-01-01 11:44 UTC: `python3 -m unittest discover -s tests -p 'test_scenario_preset.py' -v` passed 3 tests, covering repeatability, fixed seed output, actual file hashes, distinct variants and rejection; `python3 -m unittest discover -s tests -p 'test_scene.py' -v` passed 12 tests; `python3 scripts/build_scene.py --check` passed. No Gazebo rendering, vehicle clearance or physical validation was performed. Next integrate the preset identity and hashes with run recording and inspect variants in the supported renderer before using them for flight experiments.

## Declared public presets

`scene/manifests/courtyard-presets.json` is the explicit public seed list. The
current build declares seeds 42 and 43. Run
`python3 scripts/build_declared_presets.py --output /tmp/aerotrace-scenarios`
to generate those seeds into a clean output directory. `npm run build` runs
the same generator in isolated temporary staging, verifies source, per-file
and identity hashes, then publishes only declared seed folders plus the index
used by the observer. Duplicate or out-of-range seeds, missing source input,
extra or missing generated files, and changed artifact bytes fail closed.
Repeated builds are byte-identical. These are generated synthetic fixtures;
they do not establish Gazebo rendering, flight performance or physical validity.

Build workflow verification recorded 2027-01-01: `python3 -m unittest -v
tests.test_declared_presets tests.test_scenario_preset` passed 6 tests;
`node --test tests/web/scenario-preset.test.mjs` passed 2 tests; and
`git diff --check` passed. The full Python discovery ran 494 tests and reported
3 failures and 2 errors outside this focused preset check. The full web suite
could not exercise the static build because `dist/public` was absent. `npm run
build` stopped in the existing provenance gate: the checkout lacks the four
pinned `node_modules/three` files (license, core, module and OrbitControls),
so no public build was produced. Install the lockfile dependencies, then rerun
`npm run build` and `node --test tests/web/*.test.mjs` to verify publication.
