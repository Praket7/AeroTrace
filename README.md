# AeroTrace Lab

Contributors can reproduce the pinned fast-unit CI sequence with [`./scripts/check-fast-unit.sh`](docs/fast-unit-check.md).

The public build regenerates the declared seeded courtyard presets from [`scene/manifests/courtyard-presets.json`](scene/manifests/courtyard-presets.json); see [scenario preset build notes](docs/courtyard.md#declared-public-presets) for the command and scope.

A visual drone simulation and flight-policy debugging workstation. The goal is to make the camera frames, actions and trajectory behind a simulated flight inspectable together.

## Status

Version 1 recording contracts, a validated synthetic camera configuration, a one-shot Gazebo camera input adapter, and synthetic coordinate-transform checks are available; see [schemas and evidence](docs/schemas.md). See [camera adapter and fixture evidence](docs/gazebo-camera.md) and the [synthetic MAVLink telemetry mapping](docs/telemetry.md). A conditional clock interpolation helper and synthetic drift tests are described in [clock mapping](docs/clock-mapping.md). A bounded per-stream reorder buffer and synthetic ordering tests are described in [sample reordering](docs/reordering.md). In-memory capture and delivery IDs with synthetic lineage tests are described in [frame identity](docs/frame-identity.md). A versioned synthetic observer telemetry envelope and incompatible-client checks are described in [observer protocol](docs/observer-protocol.md). A bounded subscriber fan-out and synthetic slow-consumer test are described in [bridge backpressure](docs/bridge-backpressure.md). A transport-independent connection lifecycle and synthetic disconnect/reconnect tests are described in [connection lifecycle](docs/connection-lifecycle.md). A fixed loopback-only SITL control transport and fixture-driven setpoint lifecycle are described in [SITL control isolation](docs/sitl-control.md); no control runner or live endpoint has been validated. A validated run metadata writer is described in [run manifests](docs/run-manifest.md); it has only synthetic test evidence. A local [frame recording store](docs/frame-store.md) persists linked capture and delivery images with checksum-verified lookup; it is tested with synthetic data and is not yet integrated into a run. A local [telemetry recording stream](docs/telemetry-stream.md) round-trips synthetic poses, actions and events with source clocks and units. A local [recording lifecycle](docs/recording-lifecycle.md) reserves distinct run directories and records clean or interrupted sessions; its evidence is synthetic and it is not yet connected to capture. A synthetic [replay index](docs/replay-index.md) provides simulation-time seeking and explicit freshness limits; it is not yet a replay player. Synthetic [replay state reconstruction](docs/replay-state.md) supports deterministic event reducers and backward seeks; recorded policy-state integration remains open. A [versioned local policy adapter contract](docs/policy-adapter.md) validates synthetic inputs, declared privileges and bounded outputs; new run manifests record the policy privilege declaration. A [trusted local plugin loader](docs/policy-loader.md) adds a subprocess deadline and CPU/file limits; it is not a security sandbox or a simulator integration. A synthetic [stateful policy replay](docs/policy-replay.md) compares matched invocation sequences from a common reset; real policy and recording integration remains open. A synthetic [directory bundle importer](docs/bundle-integrity.md) checks inventory versions, paths, hashes and required declared files; it is not yet connected to recording or replay. A synthetic [read-only sample adapter](docs/data-adapter.md) exposes the same snapshot query for live-labeled and recorded-labeled inputs, including explicit missing frames; it is not connected to a live producer or recorded artifacts. A [synthetic frozen-input comparison](docs/frozen-input-comparison.md) exercises matched recurrent replay and hand-checkable scalar deviation metrics; recorded policy integration remains open. A synthetic [input delay queue](docs/delay-queue.md) selects bounded, timestamped camera lineage with explicit startup behavior; it is not yet connected to policy invocation. These helpers do not establish live integration. An original-geometry industrial courtyard blockout, canonical scene contract and reproducible SDF and browser-data exports are available; see [scene provenance and evidence](docs/courtyard.md). Analytical pad markings, approach/occlusion fixtures, and a recessed building assembly are specified and tested; a labeled facade geometry projection is available. Rendered scene and flight acceptance remain open.

P0-01 has a pinned compatibility profile and executable prerequisite/topic
checks, but the live integration gate remains open. The profile targets PX4
v1.16.0, Gazebo Harmonic and macOS 15 Sequoia on Apple Silicon. The current
observed host is macOS 27.3.1, outside Gazebo's documented macOS binary target;
no live camera or telemetry messages have been proven. See
[the compatibility gate and evidence](docs/compatibility.md). A disconnected workstation shell is available; simulator
and replay integration are not yet delivered. Reference images
are generated concepts and contain illustrative data.

Native mission telemetry now defaults to PX4's documented loopback GCS UDP
port 14550, separate from the fixed 14540/14580 control transport. The focused
loopback test verifies that the two sockets route telemetry and a matching
control ACK independently. This does not validate a host PX4/Gazebo mission;
see [native mission endpoint assumptions and checks](docs/native-mission-harness.md).

### Private native observation capture

On a supported host with the pinned PX4 checkout, capture read-only raw
Gazebo camera/world-clock and PX4 quaternion/position samples with:

```sh
PYTHONPATH=. python3 scripts/capture_native_observation.py \
  --px4-dir /path/to/PX4-Autopilot \
  --output /path/to/private/native-observation.json
```

The command starts one uniquely partitioned `gz_x500_mono_cam` SITL process,
waits up to 30 seconds for camera, `gz.msgs.Clock`, and source 1/1 PX4 attitude
and position data, then records for the requested duration. It stops its
process group on exit, refuses to overwrite evidence, and sends no flight
commands. Camera timestamps and the Gazebo clock are recorded as shared clock
provenance, not independent calibration pairs. The capture has not been run in
this work block; native host capture remains unverified. See [native
calibration preparation](docs/native-preparation.md).

A local [PX4/Gazebo process supervisor](docs/compatibility.md#launch-and-smoke-evidence) now wraps the pinned camera SITL command with startup-window monitoring, combined logs, process-group cleanup, and optional loopback UDP conflict probes. Its behavior is tested with fake child processes; native launch remains unverified.

The [Gazebo topic discovery tool](docs/gazebo-topic-discovery.md) inspects runtime topic names and publisher types and offers an explicit one-message camera/odometry probe. Tests use mocked CLI responses; this checkout had no live Gazebo topics to validate.

The [native capture seam](docs/native-capture.md) forwards Gazebo camera and PX4 `LOCAL_POSITION_NED` observations into the durable run recorder and serves a loopback browser workstation with independent source clocks and stale states. A separate [native transport smoke flow](docs/native-transport-at-005.md) checks bounded live reception without saving payloads. Earlier local evidence recorded an image publisher and MAVLink telemetry, but the latest bounded probe on 2027-01-01 received no camera or telemetry samples and Gazebo pose transport timed out. The workstation path has constructed-data endpoint coverage only. Clock alignment, coordinate calibration and policy-input delivery remain unverified.

A [synthetic optical flow viewer](docs/optical-flow.md) displays optional sparse estimated displacement and invalid samples; recorded-frame integration remains open.

[Camera delivery metrics](docs/camera-metrics.md) report conditional age bounds, repeated deliveries and undelivered capture identities; tests use synthetic data.

The local [PX4 ULog importer](docs/ulog-import.md) maps local-position, attitude and arming/navigation state-change records with explicit missing values and unaligned boot timestamps. The browser workstation accepts its privacy-filtered JSON export and displays topic/instance counts, provenance, observed reset-counter changes and missing-data warnings. This is recorded-data inspection, not synchronized replay. The direct-decoder oracle uses an external pinned sample; that sample has no observed status transitions and remains outside Git because data-specific redistribution rights are unverified.

[Trajectory error metrics](docs/trajectory-metrics.md) compute exact-time position and commanded-path errors for aligned metric-frame samples, with explicit missing data; tests use synthetic examples.

[Reference comparison reports](docs/reference-comparison.md) summarize two independently selected log segments with explicit units, component coverage, missing data, and limitations; the synthetic examples do not support causal conclusions.

A synthetic [aligned comparison view](docs/aligned-comparison.md) shows divergent trajectories at shared or independent simulation times and a fixed-window synthetic metric table; alignment uncertainty is unknown and recorded-run integration remains open.

[Mission outcome comparison](docs/mission-comparison.md) reports per-run success, duration, dwell and failure reasons with explicit undefined values; tests use synthetic outcomes.

A [closed-loop experiment manifest](docs/closed-loop-experiment-manifest.md) validates paired synthetic run declarations and rejects mismatched comparison settings; it is not connected to a simulator or a run recorder.

A versioned [experiment reproduction command](docs/experiment-reproduction.md) verifies pinned input digests, exports a seeded fixed configuration, and records command output provenance; its fixture is synthetic and does not establish simulator repeatability.

A [reconstruction import boundary](docs/reconstruction-import.md) checks declared rights, scale, coverage and asset integrity using an authorized synthetic fixture; it does not reconstruct or render a real site.

A hand-authored [synthetic fixture bundle](docs/synthetic-fixture-bundle.md) verifies repeatable decoding and known camera, timing, and position outcomes without a simulator. It is not a recorded or physically validated run.

Install the observer dependency with `npm ci` (if the default npm cache is unwritable, use `npm ci --cache /tmp/aerotrace-npm-cache`), then run `python3 -m http.server 8000` from the repository root and open `http://localhost:8000/web/`. The Three.js observer uses canonical courtyard geometry and a labeled synthetic fixture pose; it is not a live view or policy camera. Its observer-only [material presets](docs/material-quality-presets.md) include a local frame-cost measurement; they do not affect policy inputs. The [policy camera panel](docs/policy-camera-panel.md) displays a labeled synthetic delivered-frame fixture with capture age and missing/stale handling; it is not connected to a policy. The [frame provenance inspector](docs/frame-provenance-inspector.md) inspects the displayed synthetic fixture; recorded-frame integration remains open. The [scene hierarchy](docs/scene-hierarchy.md) provides stable-ID selection and a non-3D table for canonical objects. The [telemetry inspector](docs/telemetry-inspector.md) displays a fixed labeled synthetic pose, velocity, attitude and simulation clock with unavailable-value handling and an illustrative, source-labeled speed-envelope warning; telemetry remains disconnected. The [playback transport and timeline](docs/playback-transport.md) share a synthetic cursor for a plotted position series, events and failure bookmarks; they do not drive the observer, camera or inspector telemetry. The [investigation view](docs/investigation-view.md) follows that cursor and shows an explicitly synthetic frame pair, decision and poses at one exact fixture time; recorded-data integration remains open. [Local investigation bookmarks](docs/investigation-bookmarks.md) save timestamped notes with versioned JSON import/export; they do not annotate recorded runs. The [fidelity status panel](docs/fidelity-status.md) keeps scene, sensor, dynamics and physical-validation evidence boundaries visible. See [workspace accessibility evidence and limitations](docs/workspace-accessibility.md), [observer viewer evidence and limitations](docs/observer-viewer.md) and [workstation shell](docs/workstation-shell.md).

A [static public build and Netlify deployment configuration](docs/public-build.md) package the synthetic workstation and its local assets without PX4 or a live control endpoint. Its browser rendering and recorded-replay release gates remain open.

An opt-in [hosted live snapshot path](docs/hosted-live.md) adds an authenticated Vercel Blob ingest API, stale-safe public reads, and a local JPEG publisher for the existing loopback native recorder. Its unit tests use constructed/fake samples; no production deploy or native simulator publication has been performed. The homepage selects hosted live mode on HTTPS and keeps synthetic preview behind an explicit button. Advanced tools now have separate scene, calibration, replay, analysis, evidence and log views.

A [clean installation check](docs/clean-installation.md) covers the standalone synthetic setup and records the unsupported simulator-host and browser-validation limits.

The [release provenance audit](docs/release-provenance-audit.md) records outstanding asset rights, hash, distribution notice and acceptance-evidence gaps.

See the [release readiness report](docs/release-readiness.md) for the P0 acceptance evidence, open gates and reproducible checks.

The [final public workstation acceptance pass](docs/final-public-release-acceptance.md) records current build, suite, privacy, browser and native-runtime results.

## Planned first release

- One reproducible industrial courtyard scenario. Seeded, versioned prop variants can be generated separately; see [scenario preset instructions](docs/courtyard.md#seeded-scenario-preset-at-080).
- A distinct, unrendered [service-yard blockout](docs/service-yard.md) with generated scene data and analytical clearance; visual review and policy generalization remain open.
- A supported PX4/Gazebo software-in-the-loop integration.
- A browser observer with synchronized policy camera and telemetry.
- Recorded run replay and a controlled baseline versus input-delay comparison.
- Reproducible evidence bundles and a publicly accessible interactive demo.

## Development

The declared PX4 compatibility-profile interpreter is Python 3.10.18. The
separate fast-unit CI profile uses Python 3.11 and is documented in the
[fast-unit setup](docs/fast-unit-check.md). Current repository checks use the
Python standard library; PX4 Python setup packages have a hash-locked
resolution for the compatibility profile, while Homebrew-native dependencies
remain unlocked. See [setup limits and evidence](docs/compatibility.md#lock-and-platform-limits).
From a fresh checkout, run `python3 scripts/diagnose_install.py` to report the
Python, Node, npm, optional decoder, and native-tool versions before installing
anything. It does not change system settings; missing decoder or native tools
are reported as optional for the synthetic browser workflow.
Run the standard-library checks with `python3 -m unittest discover -s tests -v`.
Run `python3 scripts/preflight.py --px4-dir /path/to/PX4-Autopilot` for local
compatibility checks. Fixture mode is synthetic and never counts as live proof.
For the static synthetic workstation, install the locked Node dependencies with
`npm ci`, build with `npm run build`, then serve the repository root with
`python3 -m http.server 8000` and open `http://localhost:8000/web/`. The build
and browser fixture do not demonstrate a live simulator, policy input,
recorded-run replay, or physical flight; see the [clean-install evidence](docs/clean-installation.md)
and [release readiness](docs/release-readiness.md).

## License

MIT. Third-party assets retain their respective licenses. Record provenance before adding any assets.

Ground construction is an unrendered partial fixture with bounded concrete, asphalt and gravel regions; metric-scale texture maps and renderer review remain outstanding. See [courtyard notes](docs/courtyard.md#ground-regions-at-004-increment).

The browser observer includes a reproducible seeded courtyard preset workflow; see [preset selection and native scene reproduction](docs/scenario-presets.md).

The courtyard manifest assigns collision roles to every object. Run `python3 scripts/build_scene.py --debug-report /tmp/aerotrace-roles.html` for a diagnostic inventory; see [courtyard notes](docs/courtyard.md) for the limited geometric clearance fixture and remaining renderer and vehicle checks.

The original [X500 observer mesh](scene/observer/x500-observer.obj) is a static, visual-only scale approximation with [pivots and bounds](scene/observer/x500-observer.json); see the [courtyard notes](docs/courtyard.md) for its source dimensions and limitations. Regenerate it with `python3 scripts/build_observer.py` or verify it with `python3 scripts/build_observer.py --check`.

Asset provenance and rights gaps are tracked in the [asset inventory](scene/manifests/asset-provenance.json). Run `python3 scripts/validate_assets.py` to check shipped visual assets; it currently reports unresolved license and redistribution status for the three generated concept boards. See [provenance scope and evidence](docs/courtyard.md#asset-provenance-inventory-at-007).

The [scene transform fixture](docs/courtyard.md#browser-and-gazebo-scene-transforms-at-008) compares exported box bounds and landmarks in the common Z-up world frame; it does not validate renderer output.

A versioned [camera calibration importer](docs/calibration-import.md) validates intrinsics, distortion metadata and provenance with synthetic fixture evidence; it does not apply distortion or establish measured calibration.

A separate [calibration target](docs/courtyard.md#separate-calibration-target-at-009) provides metric corner coordinates and two ideal camera poses; its analytic projection checks are not rendered or physical camera validation.

The five [reference view specifications](scene/manifests/reference-views.json) retain observer camera settings for future captures. Run `python3 scripts/validate_reference_views.py` to validate their scene references and camera parameters. Renderer captures and visual acceptance remain outstanding; see [courtyard evidence](docs/courtyard.md#reference-view-specifications-at-010).

A planned [motion regression path](docs/motion-regression.md) provides repeatable observer poses; renderer capture and temporal visual inspection remain outstanding.

A classical [pad marker detector](docs/marker-detector.md) operates on supplied camera frames and has synthetic positive, partial and absent-image tests; rendered sensor and mission validation remain open.

Synthetic [pad projection calibration](docs/projection-calibration.md) projects authored corners with explicit camera intrinsics and extrinsics; synthetic residual and orientation checks are available, but it has not been compared with rendered sensor images.

A [bounded visual correction proposal](docs/visual-correction.md) converts synthetic detector results to body-horizontal simulated velocity setpoints and returns zero on detection loss. It is not connected to PX4; detector calibration and closed-loop validation remain open.

A synthetic [mission state machine](docs/mission-state.md) declares acquisition, approach, hold, success and failure transitions. It is not connected to observations or flight control. A separate [sampled mission outcome rule](docs/mission-outcome.md) evaluates configured tolerance, dwell, timeout and failure reasons; it is not integrated with the state machine or a runner.

A synthetic [policy deadline supervisor](docs/policy-timeout.md) applies a zero-velocity fallback and records in-memory timeout and recovery events. It requires an independent scheduler and is not connected to SITL or hardware.

A reproducible [classical baseline image-sequence fixture](docs/baseline-mission.md) records detector and velocity-proposal outputs, including loss. It is open-loop synthetic data; the supported simulator mission and its outcome remain untested. A [no-perturbation repeat](docs/baseline-mission.md#no-perturbation-fixture-repeat-at-060) retains individual synthetic trials and summarizes fixture output variation; it does not measure flight repeatability.

A bounded [synthetic perturbation sweep](docs/perturbation-sweep.md) exercises separate delay, Gaussian blur and seeded noise on reproducible fixture images. It does not yet run a policy or a recorded or closed-loop mission.

A standalone [experiment evidence report](docs/experiment-report.md) exports one verified bundle's declared configuration, events, and sampled position metric. A [versioned JSON interchange](docs/experiment-report.md#portable-report-and-annotations-at-099) preserves that report and timestamped review notes for re-import; a CLI can [add notes](docs/experiment-report.md#adding-a-review-note-at-088) to an existing export. The example is synthetic; replay annotation integration, paired comparisons and recorded-run integration remain open.

The [native recording export](docs/native-replay-export.md) CLI packages a finalized native recorder directory as a deterministic, verified replay bundle. Export and replay both accept `--max-bytes` (64 MiB default); replay's bound covers raw snapshot bytes, with decoded records and indexes adding memory overhead. Fixture import, configured-bound and seek checks pass; no host recording was available, and telemetry export requires the recorded clock to match the declared simulation clock.

Procedural concrete, painted-steel, bare-metal and asphalt study maps and their limitations are documented in [material swatches](docs/material-swatches.md). They have not yet been compared in Gazebo and the browser.

The [texture scale and UV audit](docs/texture-uv-audit.md) contains labeled CPU projection fixtures for proposed courtyard mappings; the scene's actual renderer integration and grazing-motion review remain open.

The courtyard includes a preliminary localized wear study; its actual renderer views and visual acceptance remain open. See [courtyard documentation](docs/courtyard.md#localized-wear-study-at-065-partial).

The partial [daylight preset](docs/daylight-preset.md) records a shared sun direction and renderer-specific ambient and exposure assumptions. Contact-shadow captures and renderer acceptance remain outstanding.

A separately generated [low-sun preview](docs/low-sun.md) changes the Gazebo sun direction only. Matched sensor captures and mission comparison remain outstanding.

[Sensor timing](docs/sensor-timing.md) measures fixture capture intervals and delivery ages with declared clock bounds; no live sensor timing has been validated.

The [asset budget report](docs/asset-budget.md) inventories prototype browser geometry, material swatches and a synthetic fixture; the public default replay download remains unmeasured.

The static build includes a [synthetic interactive walkthrough](docs/public-build.md#synthetic-walkthrough-at-075). It is illustrative fixture data, not a recorded flight; the public recorded-replay release gate remains open.

The [replay browser test](docs/replay-browser-test.md) exercises the current synthetic fixture and documents its browser-run limitations and the missing recorded-camera selection case.

The [local batch queue](docs/batch-queue.md) runs bounded paired synthetic delay fixtures with per-run status and cooperative cancellation. It does not launch or validate simulator flights.

Scene validation: run `python3 scripts/validate_scene.py` from the repository root
(or pass a version 1 manifest path and `--root` for its asset paths). Errors
produce exit code 1; warnings do not. The command checks metre units, finite
positive axis-aligned box dimensions and scene bounds, declared asset outputs,
collision roles, and generated SDF box poses and visual/collision dimensions.
Each observer view may declare `clip_m: [near, far]` in metres; the validator
checks the target depth against those planes. Missing planes are warnings, not
proof of a clear view. It does not check the full view frustum, occlusion,
mesh contents, sensor cameras, or physics contacts. See
[scene validation evidence](docs/scene-validation.md).

The [held-out camera evaluation](docs/measured-camera-evaluation.md) reports reprojection residuals for supplied calibration and chessboard images with declared corner uncertainty. Its automated example is synthetic; no measured camera result is included.

For an offline comparison of a trusted local model with the classical visual controller, see [learned policy evaluation](docs/learned-evaluation.md). This matched-frame evaluation is not a live or closed-loop flight test.

The [held-out baseline mission evaluator](docs/policy-mission-evaluation.md) reports outcome coverage and success/failure rates only for sequences with explicit outcome labels. Its checked-in example is synthetic; no real labeled mission outcomes are available.

A synthetic [declared reconstruction view envelope](docs/view-envelope.md) flags camera positions and directions outside a configured box and cone. It does not establish actual capture coverage or real-site validation.

The [renderer comparison protocol](docs/renderer-comparison.md) includes a tested synthetic RGB frame-difference helper. Actual matched renderer captures, timing and closed-loop evaluation remain outstanding.

The [physical reference protocol](docs/physical-reference-protocol.md) defines held-out measurements, uncertainty and operating-envelope reporting. Its tested scalar example is synthetic and makes no physical validation claim.
# Reference data

Pinned external test inputs and their cache procedure are documented in [reference-data.md](docs/reference-data.md). The pyulog upstream sample has unverified data-specific rights and is kept outside Git.

## Industrial workstation visual study

The browser opens a reference-inspired courtyard preview. The primary page contains one viewport; [Advanced tools](web/tools.html) keeps scene inspection, camera and telemetry provenance, replay, comparisons, bookmarks and ULog review in focused views. Live camera and telemetry appear only from a fresh local native session or the opt-in hosted publisher described in [hosted live setup](docs/hosted-live.md). Preview data stays labeled as synthetic. World ENU ↔ PX4 local NED remains uncalibrated until explicit registration evidence is supplied. See the [workstation guide](docs/reference-workstation.md) and [calibration requirements](docs/PRD.md#372-coordinate-calibration-and-tool-navigation).

### Offline world position registration

`python scripts/fit_world_registration.py pairs.json --registration registration.json --report report.json --max-heldout-m 0.15` fits only translation with the fixed ENU→NED rotation, after the input explicitly declares aligned axes. Input must name both origins, state acquisition clock provenance and uncertainty, and mark at least three fit pairs plus one heldout pair. Each pair contains `pair_id`, `split`, `world_enu_m` and `px4_local_ned_m`. The tool hashes the original input bytes into the accepted registration document and writes metre residuals to the separate report. The threshold is an explicit caller choice. Clock provenance and uncertainty are declarations, not synchronization proof; samples must be paired from acquisition evidence, never arrival order. Historical simulation data does not establish a live PX4 origin. This is a translation-only offline calibration, not physical validation.
