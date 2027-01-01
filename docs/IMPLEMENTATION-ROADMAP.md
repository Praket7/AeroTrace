# Implementation roadmap

This ordered roadmap expands the PRD into 100 reviewable increments. Each increment receives an independent review of its committed snapshot. Reviews are advisory and record limitations. Unsupported native or physical validation remains explicitly unverified. The P1 and P2 items are expansion work and may exceed the initial 60-hour estimate.

The current implementation status is reflected in Git history and the project’s operational queue. Task descriptions reference [the PRD](PRD.md).

| ID | Scope | Task | Acceptance | PRD sections |
|---|---|---|---|---|
| AT-001 | P0 | Canonical scene contract | Define metric origin, bounds, stable object IDs and visual/collision references; reject duplicate IDs and invalid bounds in tests. | 17,24,29 |
| AT-002 | P0 | Pad and approach layout | Specify asymmetric pad markings and approach/occluded viewpoints; test pad dimensions and camera visibility assumptions. | 17,29 |
| AT-003 | P0 | Building assembly detail | Add or refine recessed door, threshold, roof lip and attached conduits; inspect silhouettes from the facade view. | 17,29 |
| AT-004 | P0 | Ground region construction | Separate concrete, asphalt and gravel regions with metric texture scale and non-coplanar paint; validate region bounds. | 17,29 |
| AT-005 | P0 | Boundary and prop placement | Give walls, bollards and cabinets stable IDs and collision roles; test clearance and decorative-only flags. | 17,29 |
| AT-006 | P0 | Drone observer mesh | Provide scale-matched body, arms, rotors and camera mount for observer rendering; check pivots and bounds. | 17,29 |
| AT-007 | P0 | Asset provenance validation | Validate source URL, license, hash, units and redistribution status for every shipped asset; flag missing records. | 17,24,30 |
| AT-008 | P0 | Scene export consistency | Export or resolve common scene transforms for browser and Gazebo; compare known landmark coordinates in a fixture. | 24,30 |
| AT-009 | P0 | Calibration scene | Add a separate known-corner calibration target and camera poses; verify metric corner ordering without cluttering the public scene. | 17,29 |
| AT-010 | P0 | Reference view manifest | Store repeatable establishing, low, facade, pad and shadow views with renderer settings; validate every referenced view. | 17,26 |
| AT-011 | P0 | Camera configuration contract | Represent resolution, intrinsics, body extrinsics, rate and encoding explicitly; reject invalid or nonfinite values. | 8,21 |
| AT-012 | P0 | Gazebo camera adapter | Implement a local simulated camera input adapter with typed payload validation and clear unavailable state; test with labeled fixtures. | 5,8 |
| AT-013 | P0 | Telemetry adapter | Map supported simulated telemetry into explicit frames and units; test missing and malformed messages. | 5,8 |
| AT-014 | P0 | Clock mapping | Track source time and arrival time separately, estimate mapping uncertainty and flag unsupported alignment; test drift fixtures. | 8 |
| AT-015 | P0 | Out-of-order handling | Bound reorder buffering and count duplicates and late samples; test deterministic ordering at buffer limits. | 8 |
| AT-016 | P0 | Frame identity tracking | Assign stable capture and delivery identities across transformations; test repeated frames and missing IDs. | 8,21 |
| AT-017 | P0 | Bridge stream protocol | Version the local observer message envelope with explicit units and source labels; test incompatible clients. | 5,8 |
| AT-018 | P0 | Bridge backpressure | Bound subscriber queues and report dropped frames without blocking the simulator; test a slow consumer. | 5,23 |
| AT-019 | P0 | Connection lifecycle | Expose connecting, live, stale and disconnected states with timestamps; test disconnect and reconnect transitions. | 5,11 |
| AT-020 | P0 | SITL isolation check | Restrict the control adapter to the documented local simulation configuration; test rejection of unsupported endpoints. | 5,7 |
| AT-021 | P0 | Run manifest writer | Write revision, versions, scene hash, policy identity, seeds and clock metadata; validate missing required fields. | 8,24 |
| AT-022 | P0 | Frame recording store | Persist original and delivered image references with checksums and timestamps; test lookup and corruption detection. | 8,24 |
| AT-023 | P0 | Telemetry recording stream | Record poses, actions and events with source timestamps and units; test round-trip preservation. | 8 |
| AT-024 | P0 | Recording lifecycle | Handle start, stop and interrupted sessions with explicit incomplete status; test recovery without overwriting prior runs. | 8,24 |
| AT-025 | P0 | Replay index | Index samples by simulation time with deterministic tie handling; test missing intervals and seek boundaries. | 8,12 |
| AT-026 | P0 | Replay state reconstruction | Rebuild state at a seek point from checkpoints or ordered events; compare sequential and random seeks. | 8,12 |
| AT-027 | P0 | Stateful policy replay | Support verified policy-state restoration or replay from reset; test that isolated frames are never treated as equivalent. | 8,9 |
| AT-028 | P0 | Bundle integrity checks | Validate schema versions, paths, hashes and missing artifacts on import; test corrupt and unsafe bundle entries. | 8,12 |
| AT-029 | P0 | Replay data adapter | Expose recorded samples through the same read-only interface as live data, labeling provenance; test absent camera frames. | 8,11 |
| AT-030 | P0 | Deterministic fixture bundle | Ship a small synthetic run with declared provenance and known outcomes; verify reproducible decoding and metrics. | 8,24 |
| AT-031 | P0 | Workstation shell | Build a responsive graphite workspace with navigation, viewport, inspector and timeline regions; verify desktop layout and narrow collapse. | 11,16,37 |
| AT-032 | P0 | Observer scene viewer | Render the canonical scene and vehicle pose in Three.js with labeled simplified geometry; test coordinate placement. | 11,22 |
| AT-033 | P0 | Policy camera panel | Display only delivered policy frames with capture age and source labels; verify stale and missing-frame states. | 11,21 |
| AT-034 | P0 | Scene hierarchy | Select scene objects by stable ID and show properties in an accessible tree; provide a non-3D selection alternative. | 11,37 |
| AT-035 | P0 | Telemetry inspector | Show pose, velocity, attitude and simulation clock with units and frame labels; test unavailable values. | 11,37 |
| AT-036 | P0 | Playback transport | Add pause, resume, single-step, speed and seek with keyboard controls; test cursor boundaries. | 11,37 |
| AT-037 | P0 | Synchronized timeline | Plot telemetry and events against the shared cursor with explicit units; test selection and missing samples. | 11,37 |
| AT-038 | P0 | Frame provenance inspector | Inspect capture ID, delivery age and transform chain for a selected frame; verify values against the recording. | 11,37 |
| AT-039 | P0 | Investigation view | Show original and delivered frames, policy decisions and true versus estimated pose at the selected time; mark unsupported relationships. | 11,37 |
| AT-040 | P0 | Accessible workspace states | Add visible focus, semantic labels, reduced-motion behavior and non-color status cues; run keyboard and accessibility checks. | 11,37 |
| AT-041 | P0 | Responsive performance | Profile the observer at documented viewport sizes and add a low-cost preset; record hardware and measured frame rates. | 11,23 |
| AT-042 | P0 | Policy adapter contract | Define versioned inputs, outputs, declared privileges and diagnostics for a local policy; test malformed responses. | 7 |
| AT-043 | P0 | Visual marker detector | Implement a classical detector for the authored pad marker on supplied camera images; test positive, partial and absent markers. | 7 |
| AT-044 | P0 | Projection calibration | Project known pad corners using camera intrinsics and extrinsics; test against synthetic reference coordinates. | 7,21 |
| AT-045 | P0 | Bounded visual correction | Convert marker error into bounded simulated setpoints with explicit units; test saturation and lost detection. | 7 |
| AT-046 | P0 | Mission state machine | Implement acquisition, approach, hold, success and failure states with declared transitions; test each transition. | 7 |
| AT-047 | P0 | Mission outcome rules | Calculate completion from tolerance and dwell with timeout and failure reasons; test boundary cases. | 7,9 |
| AT-048 | P0 | Policy timeout handling | Apply a documented simulated fallback when a policy misses its deadline; test timeout and recovery without real hardware. | 7 |
| AT-049 | P0 | Policy privilege disclosure | Record whether a policy uses ground truth or only declared observations; reject undeclared inputs in the adapter. | 7 |
| AT-050 | P0 | SITL setpoint lifecycle | Implement local SITL-only proof-of-life and acknowledgment handling where supported; test state transitions with fixtures and document live limits. | 5,7 |
| AT-051 | P0 | Baseline mission demonstration | Run the classical visual baseline on the supported simulator if available, otherwise provide a labeled fixture and precise blocker; record actual outcome. | 7,10 |
| AT-052 | P0 | Delay queue transform | Implement deterministic input delay with startup semantics, bounded storage and frame IDs; test zero and nonzero delay. | 9 |
| AT-053 | P0 | Frozen input comparison | Replay matching baseline and delayed inputs from equal initial policy state; verify output divergence metrics on known data. | 9 |
| AT-054 | P0 | Closed-loop experiment manifest | Record initial conditions, seed and changed configuration for paired simulated runs; reject mismatched comparison settings. | 9 |
| AT-055 | P0 | Trajectory error metric | Compute aligned position and tracking errors with units and missing-data handling; verify hand-calculated examples. | 9 |
| AT-056 | P0 | Camera age metrics | Report delivery age, repeated frames and drops from source identities; test clock uncertainty and missing timestamps. | 9 |
| AT-057 | P0 | Mission outcome comparison | Compare success, dwell, duration and failure reasons across runs; show undefined metrics explicitly. | 9 |
| AT-058 | P0 | Aligned comparison view | Provide shared time or event alignment with method labels and uncertainty; test divergent trajectories without claiming identical viewpoints. | 9,11 |
| AT-059 | P0 | Comparison metric table | Show metric definitions, units, comparison windows and undefined relative changes; test zero baselines and absent samples. | 9,11 |
| AT-060 | P0 | No-perturbation repeat | Run or ingest repeated baseline trials and summarize variation; preserve failed trials and label fixture evidence. | 9,31 |
| AT-061 | P0 | Perturbation sweep | Support a bounded set of separate delay and blur settings with reproducible configs; verify transformations remain distinct. | 9,31 |
| AT-062 | P0 | Experiment evidence report | Export run IDs, configs, metrics and limitations in a self-contained report; test regeneration from the same bundle. | 9,12 |
| AT-063 | P0 | PBR material swatches | Create concrete, steel, metal and asphalt swatches with documented map channels; capture actual renderer comparisons. | 18,19,30 |
| AT-064 | P0 | Texture scale and UV audit | Validate physical repeat scale and UV orientation on hero surfaces; inspect grazing views for repetition. | 19,20 |
| AT-065 | P0 | Localized surface wear | Add restrained paint wear and weathering near plausible contact areas; review actual reference views for legibility. | 19,30 |
| AT-066 | P0 | Daylight lighting preset | Configure reproducible sun direction and ambient lighting; capture contact shadows and exposure settings. | 20 |
| AT-067 | P0 | Low-sun comparison | Add a separately labeled low-sun preset if the renderer supports it; compare sensor views and document limitations. | 20,31 |
| AT-068 | P0 | Camera projection validation | Measure reprojection residuals against known corners, with stated tolerances; test orientation and invalid calibration. | 21,26 |
| AT-069 | P0 | Sensor timing validation | Measure frame intervals and delivery age on available streams; distinguish simulated fixtures from live measurements. | 21,26 |
| AT-070 | P0 | Motion regression capture | Capture a repeatable camera path and inspect shimmer, clipping and shadow stability; record hardware and renderer settings. | 26,31 |
| AT-071 | P0 | Asset budget report | Measure scene geometry, texture sizes and default replay download against stated targets; identify over-budget assets. | 23,30 |
| AT-072 | P0 | Fidelity status panel | Show separate scene, sensor, dynamics and physical-validation statuses with evidence links; test unsupported claims remain visible. | 22,26 |
| AT-073 | P0 | Clean installation verification | Exercise documented setup in a clean supported environment where available; record exact commands and unresolved platform limits. | 12,24 |
| AT-074 | P0 | Browser production build | Build the public replay application with local assets and verify it starts without PX4; test broken asset handling. | 12,23 |
| AT-075 | P0 | Public demo walkthrough | Provide an interactive prerecorded scenario with labeled data, replay and comparison; verify visitors can inspect it without installation. | 11,12 |
| AT-076 | P0 | Deployment configuration | Prepare a static hosting deployment with reproducible build steps and no live control endpoint; verify the generated artifact locally. | 12,24 |
| AT-077 | P0 | End-to-end replay test | Exercise seek, camera selection, comparison and missing-frame states in a browser test; capture failures and screenshots. | 12,26 |
| AT-078 | P0 | Native integration evidence | Attempt the documented local SITL camera/telemetry path when available; record observed message types and blockers without fabricating success. | 12,25 |
| AT-079 | P0 | Release provenance audit | Audit licenses, asset hashes, source links and claims; flag missing rights or validation evidence with exact files. | 12,26 |
| AT-080 | P1 | Scenario presets | Version seeded courtyard variants and report scene hashes; test identical seeds and reject unsupported layouts. | 36 |
| AT-081 | P1 | Batch experiment queue | Run bounded local paired trials with cancellation and per-run status; test cancellation and partial failures. | 36 |
| AT-082 | P1 | Failure bookmarks | Create timestamped bookmarks for timeout, tracking loss and modeled collision events; test navigation with missing telemetry. | 36 |
| AT-083 | P1 | Calibration import | Import validated camera intrinsics and distortion metadata with provenance; reject malformed or unsupported files. | 36 |
| AT-084 | P1 | Envelope warnings | Flag configured simulated flight-envelope violations with threshold sources; test boundary crossings and unavailable values. | 36 |
| AT-085 | P1 | Material quality presets | Expose low, standard and high material settings with measured cost; ensure the chosen preset is recorded. | 36 |
| AT-086 | P1 | Seeded sensor noise | Add an explicit seeded noise transform separate from delay and blur; test repeatability and original-frame preservation. | 36 |
| AT-087 | P1 | Scene validation command | Check asset paths, scale, collision bounds and camera clipping from the canonical manifest; provide actionable diagnostics. | 36 |
| AT-088 | P1 | Portable review annotations | Store timestamped notes with run IDs and author-supplied text in portable exports; test round-trip and escaping. | 36 |
| AT-089 | P1 | Policy plugin loader | Load a documented local policy adapter with resource limits and explicit capabilities; test incompatible versions and timeouts. | 36 |
| AT-090 | P2 | Second scene family | Add a distinct bounded scene using the same asset and coordinate contracts; compare scene hashes and validate clearance. | 36 |
| AT-091 | P2 | Optical flow overlay | Provide an optional estimated-flow visualization with algorithm settings and invalid masks; test known synthetic motion. | 36 |
| AT-092 | P2 | PX4 log import | Import a documented subset of ULog fields with unit and clock mapping; surface missing data and test malformed logs. | 36 |
| AT-093 | P2 | Measured camera evaluation | Evaluate user-provided calibration and held-out images with residuals and uncertainty; label synthetic fixtures separately. | 36 |
| AT-094 | P2 | Learned policy evaluation | Support a user-supplied local model under explicit resource limits; record model hash and compare with the classical baseline. | 36 |
| AT-095 | P2 | Photogrammetry import boundary | Define a permitted reconstruction import manifest with scale and coverage checks; demonstrate using an authorized fixture. | 32,36 |
| AT-096 | P2 | Reconstruction view envelope | Represent supported viewpoints and flag views outside capture coverage; test boundary cases without claiming real-site validation. | 32,36 |
| AT-097 | P2 | Renderer comparison protocol | Compare matched camera poses, timestamps and image differences across supported backends; report unsupported backends honestly. | 32,36 |
| AT-098 | P2 | Physical reference protocol | Define held-out measurement inputs, uncertainty and operating-envelope reporting; test calculations on synthetic data without physical claims. | 32,36 |
| AT-099 | P2 | Experiment export interoperability | Version portable reports and annotations for re-import; test round-trip compatibility and unsupported versions. | 36,37 |
| AT-100 | P0 | Release readiness report | Map P0 acceptance criteria to tests, screenshots and unresolved limitations; document reproducible commands and remaining work. | 12,35,37 |
