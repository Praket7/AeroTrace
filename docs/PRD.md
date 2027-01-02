# AeroTrace Lab
## Drone simulation niche research and product requirements

**Working name** AeroTrace Lab  
**Research date** 31 December 2026  
**Status** Proposal, not an implemented or validated simulator  
**Planning constraint** Approximately 60 hours of active engineering effort by one developer or coding agent, with no helper agents

---

## 1. Recommendation

Build a **visual drone autonomy debugger** on top of PX4 and Gazebo. Let a user watch a simulated drone execute a civilian inspection or marked-pad approach, inspect the camera frames its policy actually received, and compare a controlled change in sensor conditions against a baseline.

The distinctive feature is a linked workflow across two kinds of experiment.

1. **Frozen-frame replay** feeds the same recorded camera frames and policy state to a policy, with one controlled image or timing perturbation. It measures how the policy's output changes at matched input times.
2. **Closed-loop rerun** starts the mission again in PX4 SITL with the same scenario and the chosen perturbation. It measures the resulting trajectory, completion and safety-envelope violations. The trajectory may diverge, so later frames need not match.

The user can see the original scene, the image delivered to the policy, the policy's output, the simulator's ground truth and the estimator's reported state on a common timeline. Every comparison records what changed and what remained fixed.

This is a practical research-tool contribution. Existing drone benchmarks, simulation test benches, replay systems and counterfactual debugging research cover important parts of it. A unique invention has not been established. The product must demonstrate a useful, reproducible workflow against those alternatives.

### 1.1 Why this fits

Your existing PX4, Gazebo and robotics work gives you a starting point. The local read-only check found an ARM64 host, a Gazebo Sim 8.16.0 command and a PX4 checkout reporting a v1.18.0-alpha-derived revision. That establishes installed tools, not a working simulator, camera bridge or validated vehicle model. Pin and test a compatible revision before implementation.

The project can be visually compelling while producing engineering evidence. It can also run as a public browser replay without requiring visitors to install PX4.

### 1.2 The key constraint

Photorealistic rendering and accurate flight dynamics are separate requirements. A beautiful scene can contain an uncalibrated vehicle. A calibrated dynamics model can render unconvincing images. Neither alone validates real-world transfer.

For 60 hours, target a polished, physically based, carefully authored scene and an instrumented PX4 SITL experiment. Fully photorealistic rendering, validated aircraft dynamics, general AI autonomy and broad sim-to-real fidelity require much more work and real measurements.

---

## 2. Research findings

### 2.1 What existing simulators already do

| System | Established capability | Implication |
|---|---|---|
| PX4 + Gazebo [1, 2] | PX4 supports Gazebo SITL, vehicle models and simulated sensors. Camera-equipped X500 variants are documented. | Reuse the flight stack and physics integration. |
| AirSim / Project AirSim / Cosys-AirSim [3–5] | Unreal-based visual simulation and autonomy interfaces, with differing project status and architecture. | Photorealistic drone simulation already exists. Check current maintenance and licensing before choosing one. |
| Flightmare [6] | Decoupled rendering and physics, with a Unity rendering component. | Separate visual and dynamics engines are established. |
| FlightBench [7] | Ego-vision quadrotor planning benchmark with configurable scenarios and photorealistic scene examples. | A new general vision-flight benchmark would overlap strongly. |
| AvoidBench [8] | Vision-based multirotor obstacle-avoidance benchmarking. | Obstacle avoidance alone is a crowded niche. |
| VisFly [9] | Efficient vision-based flight training with differentiable dynamics. | Training throughput is a mature research direction. |
| Aerialist [10] | Automates UAV system-level test definition, execution and analysis on PX4. | Automated PX4 test orchestration is established. |
| PX4 replay and failure injection [11, 12] | PX4 has replay and failure-injection facilities with prerequisites and limitations. | Reuse or compare them where applicable. |
| RVPlayer [13] | Robotic vehicle forensics using replay and what-if reasoning. | Counterfactual debugging has close prior art. |
| Browser PX4 viewers [14] | Existing projects describe browser-based views or control with PX4/Gazebo backends. | A browser cockpit alone has limited novelty. |
| Fieldproof [15] | A robotics test framework describes fault injection, replay, reports and run matrices for its reference ground robot. | Closely related evaluation workflows exist. Its README lists drone support as a future direction. |
| Crazyflow and data-driven dynamics [16, 17] | Research and software address model identification and sim-to-real fidelity. | A claim of improved physical accuracy requires held-out measurements. |

This comparison is based on documentation and publications. I did not execute these products, verify every feature or establish the absence of commercial equivalents.

### 2.2 Evidence behind the gap

Vision-based policies are sensitive to scene appearance, sensing and timing. Camera-model research studies how different image-generation choices influence downstream robotic vision [18]. FlightBench and related work evaluate flight planners across tasks [7, 8]. PX4 provides system replay and fault-injection mechanisms [11, 12].

The opportunity is a focused integration of these ideas. A developer should be able to click a flight failure, inspect the actual policy input, isolate a single perturbation in recorded-input replay, and then compare a fresh closed-loop run. The experiment should expose the assumptions and any mismatch between predicted and observed behavior.

A replayed frame experiment measures the policy's response on fixed inputs. It cannot by itself prove why a full flight failed. A controlled closed-loop rerun can show an effect within the simulator under the tested conditions. It does not establish the effect on a physical aircraft.

### 2.3 Competing niche directions

#### A. Browser drone simulator

A web-native physics engine and 3D cockpit can be accessible and visually polished. Browser flight simulators and PX4 telemetry viewers already exist [14]. Implementing an independent high-fidelity dynamics and sensor stack would consume the budget.

**Decision** Use the browser as the review interface and public replay player. Defer an independent browser physics engine.

#### B. Photorealistic digital twin

A scanned site with Gaussian splats or textured meshes can look convincing. SOUS VIDE and FalconGym 2.0 explore photorealistic visual drone simulation and editable scenes [19, 20]. Geometry, appearance, occlusion and collision models can disagree.

**Decision** Use one authored, licensed scene. Treat site capture, Gaussian-splat integration and real-world registration as later work. A digital twin requires measurements and validation of the specific site.

#### C. System-identification workbench

Fit thrust, drag and response parameters against recorded flights, then report errors on held-out flights. Existing work includes model-identification research and PX4 ULog pipelines [16, 17, 21].

**Decision** Strong alternate if real, licensed, sufficiently instrumented flight data are available. Without independent measured reference data, calibration claims would be weak.

#### D. General autonomous drone benchmark

A benchmark could compare AI planners on obstacles, moving objects, wind and varying vehicle dynamics. FlightBench, AvoidBench and FLYINGTRUST already cover major aspects [7, 8, 22].

**Decision** Avoid building a broad new benchmark. Focus on one mission and a small set of meaningful, controlled interventions.

#### E. Visual failure investigation

Link camera inputs, estimated state, policy outputs and simulator truth. Compare fixed-input replay with fresh closed-loop trials and preserve experiment provenance. Related forensic and testing frameworks make novelty uncertain [10, 13, 15].

**Decision** Recommended because it has a testable end-to-end workflow and a clear public demonstration. Recheck direct competitors before claiming a distinct capability.

---

## 3. Product goals

### 3.1 Primary user

A robotics developer investigating why a vision-based policy performed poorly in a simulated inspection or landing-pad approach.

### 3.2 Secondary users

An educator demonstrating the difference between simulator truth, estimated state and the camera input. A researcher comparing a baseline and modified policy under matched scenarios.

### 3.3 Jobs to be done

- Run a reproducible simulated mission with a known world and vehicle configuration.
- Watch the mission from an external viewpoint and through the actual policy camera.
- Compare true and estimated trajectories and identify timing gaps.
- Inspect the exact frame and policy output around a failure.
- Change one supported camera condition and rerun the experiment.
- Export enough evidence for another developer to reproduce the comparison.

### 3.4 Non-goals

- Flight certification, physical aircraft safety validation or operational flight control.
- General-purpose autonomous navigation across arbitrary environments.
- Training a large foundation model or implementing a new autopilot.
- Replacing Gazebo, PX4, Unity, Unreal or a complete digital-twin pipeline.
- Claims of validated aerodynamic fidelity without real-flight evidence.
- Public internet access to a live simulator or unrestricted flight-control endpoints.

---

## 4. First release

### 4.1 P0 features

- One PX4 SITL vehicle and one version-pinned Gazebo world.
- One civilian mission such as approaching and holding above a marked landing pad.
- A camera view that supplies the actual policy input, with explicit frame timestamps.
- A browser viewport showing the scene and vehicle pose from telemetry.
- A local bridge for simulator truth, PX4 state and policy outputs.
- One documented policy interface and a working baseline controller.
- One small learned vision policy if the training and integration gate succeeds, with the baseline retained for comparison.
- Two camera perturbations, initially image blur and bounded frame delay.
- Synchronized recording, replay, scrubbing and side-by-side comparisons.
- Frozen-input replay and closed-loop rerun with labeled differences.
- A public static replay demo and a local reproducible run procedure.
- Unit tests for coordinate transforms, time alignment and metrics, plus an integration smoke test.

### 4.2 Scope gate

The first eight hours establish a working PX4/Gazebo launch, camera frames, truth pose and PX4 telemetry. If these cannot be collected reliably on the host, reduce the scope to recorded inputs and a clearly labeled replay prototype. Do not report live SITL integration as complete.

If learned-policy training does not converge within its allocated effort, ship the deterministic visual baseline and the policy interface. Label it a baseline controller. A pretrained or learned model is an optional artifact until verified.

### 4.3 P1 and P2

P1 may add a second world, depth sensing, richer camera effects, batch runs, report export, a second policy and imported ULog analysis. P2 may add real-flight calibration, hardware-in-the-loop, a photogrammetric scene, multi-vehicle experiments and an optional high-end renderer. Each is a separate project estimate.

---

## 5. Architecture

### 5.1 Authority and data flow

1. Gazebo owns world geometry, simulated physics and sensor rendering.
2. PX4 SITL owns the autopilot state and control behavior.
3. The policy receives only the permitted sensor frames and explicitly documented state inputs. It returns a bounded simulated setpoint through the local adapter.
4. A local bridge records Gazebo truth, camera images, PX4 telemetry and policy decisions with their original timestamps and source identities.
5. A browser application consumes telemetry and recorded images. It renders an observer view and provides replay controls.
6. The experiment runner launches independent baseline and perturbed runs and records configuration, versions and results.

Use one canonical world description for Gazebo and the browser's observer scene. Export matching meshes and transforms where possible. If the observer scene is simplified, label it. The camera image is the Gazebo sensor output after the declared policy-side transformation.

### 5.2 Integration options

Start with a direct MAVLink connection to SITL for telemetry and the bounded simulated control interface. Confirm the endpoint from the actual PX4 boot configuration. ROS 2 is optional for P0. If used, match px4_msgs to the firmware and keep the macOS toolchain separation documented by PX4 [23].

Gazebo Transport or a supported ros_gz_bridge message path can carry camera and pose data. The bridge supports selected message types only [24]. Verify exact message types and timestamps on the installed versions. Avoid making the browser depend on native ROS libraries.

A native bridge can serialize a downsampled image stream and telemetry over a local WebSocket. Use bounded queues and record dropped frames. The browser is an observer and local experiment interface. Do not expose a live control socket to the public internet.

### 5.3 Browser rendering

Use Three.js with WebGL 2 as the baseline for the external view. WebGPU can be evaluated as an optional enhancement. Add PBR materials, physically plausible lighting, contact shadows, a coherent sky and original or properly licensed textures. Browser visuals should match the world enough to explain the run. They are a separate observer view unless the exact same rendering pipeline supplies the policy camera.

For higher visual fidelity, evaluate an Unreal-based backend or a calibrated scene reconstruction later. Such a backend introduces platform, asset licensing, synchronization and performance costs. NVIDIA Isaac Sim has explicit GPU requirements [25]. Do not assume it runs natively on an Apple Silicon Mac.

### 5.4 macOS feasibility

PX4 documents macOS development for Intel and Apple Silicon, including Gazebo Harmonic [23]. The local Gazebo and PX4 tools were present during inspection. No live simulation was launched or qualified for this proposal.

Check native architecture and tool versions, pin dependencies, and test camera rendering on the actual machine. Gazebo documentation describes OGRE2 and platform-dependent rendering behavior [26]. Linux EGL headless instructions do not automatically apply to macOS. Keep the native PX4 build environment separate from ROS 2 environments if the latter are introduced.

---

## 6. Scene and visual requirements

### 6.1 Scene design

Use a small inspection courtyard or industrial test area with a marked pad, a few static structures, varied materials, shadows and a clearly bounded flight volume. Author geometry in metric units. Use licensed textures and models or create original assets. Provide an asset attribution manifest.

Prioritize visually coherent lighting, scale and materials over huge maps. Include a daylight preset and a low-light visual variant only if both work with the actual sensor camera. Render the scene consistently from the observer and sensor viewpoints.

### 6.2 Camera

Document resolution, field of view, intrinsics, extrinsics, update rate, exposure assumptions and image encoding. Define the camera frame relative to the vehicle body. Verify the camera orientation with a known calibration marker.

Camera perturbations are software transformations of the policy's input stream. Record both original and delivered frames. Blur is a simplified image operation, and a delay is a queueing model. Neither reproduces every effect of a physical camera.

### 6.3 Fidelity labels

Display independent status for

- Scene appearance and asset provenance.
- Sensor model and known simplifications.
- Vehicle dynamics source and parameter provenance.
- Autopilot version and configuration.
- Real-world validation status.

A status of simulated or unvalidated must remain visible when no measurement exists. Avoid a single unsupported realism percentage.

---

## 7. Policy and mission

### 7.1 Policy interface

A policy receives a timestamped camera frame and a declared set of allowed inputs. It returns a bounded setpoint and optional diagnostics. The policy manifest lists inputs, update rate, model version, dependencies and whether it uses privileged simulator state.

The primary vision policy cannot access hidden ground truth. A separate oracle controller may be used for a baseline and must be labeled as such.

### 7.2 Baseline

Implement a simple visual marker detector and bounded lateral correction for the simulated pad-approach task. Use PX4's flight controller for stabilization. Label this a classical baseline. A small trained model can later predict the marker center from synthetic frames. Split training and evaluation by scene or lighting configuration where possible, record training data provenance and compare against the classical baseline.

### 7.3 External policies

Provide a documented Python adapter or local process interface. Validate output shape, finite values, allowed bounds and timeouts. When the policy stops responding, the simulation runner must transition to a documented safe simulated fallback and record the event.

PX4 offboard mode has a proof-of-life requirement and mode transitions that must be handled explicitly [27]. Check the reported flight state and command acknowledgments in simulation. Keep the runner restricted to the intended local SITL instance and avoid any connection to real flight hardware.

---

## 8. Time, frames and recording

### 8.1 Coordinate conventions

Record the source frame for every pose. Gazebo world coordinates and PX4 local NED coordinates require an explicit transform. Document origin alignment, axis convention, quaternion ordering and body frames. Test known translations and rotations.

### 8.2 Clock alignment

Use simulator time when available and record wall-clock arrival time separately. PX4 telemetry may use a different clock. Establish and validate a clock mapping, record its uncertainty and mark samples that cannot be aligned reliably.

Do not assume that two messages arriving together describe the same simulated instant. Preserve original timestamps and report camera age at policy invocation.

### 8.3 Run manifest

Store run ID, code revision, PX4 and Gazebo versions, world hash, vehicle parameters, policy identity, camera configuration, perturbation schedule, random seeds and machine information. Save all event timestamps and data quality warnings.

### 8.4 Replay

Replay original recorded samples without rerunning physics. Support pause, seek, speed, frame stepping and synchronized plots. Seeking restores state from a checkpoint or reconstructs it deterministically. Mark missing samples instead of silently interpolating camera images.

For a stateful policy, frozen replay must replay the prior sequence or restore a verified policy state. Comparing one isolated frame can otherwise give misleading results.

---

## 9. Experiment design

### 9.1 Frozen-input experiment

Take a recorded baseline sequence and apply the declared perturbation. Run the same policy on original and perturbed sequences with matching initial policy state. Compare output deviation, detection failures, latency and time of first disagreement.

A delayed stream may repeat old frames. Record both capture and delivery timestamps. Specify what happens during startup when the delayed frame does not exist.

### 9.2 Closed-loop experiment

Restart from the same world and initial conditions. Apply the same perturbation rule in the camera-to-policy path. Compare mission outcomes with a baseline run. Record actual initial state, timing and any nondeterminism.

The perturbed trajectory can change subsequent observations. Do not align later frames as if both runs remained at the same pose. Repeat runs when nondeterminism is material and report distributions rather than one favorable result.

### 9.3 Initial metrics

- Mission completion under a stated tolerance and dwell time.
- Time to completion and failure reason.
- Position error between truth and estimate after frame and clock alignment.
- Tracking error relative to the commanded path.
- Minimum distance to modeled obstacles where geometry is available.
- Camera delivery age and dropped-frame count.
- Policy output deviation during matched frozen-input replay.
- Runtime and real-time factor.

Report units, sampling, missing data, and threshold definitions. Avoid reporting a collision-free claim when obstacle geometry or telemetry is incomplete.

### 9.4 Example investigation

A baseline policy approaches a pad and holds within the declared tolerance. A delayed camera stream causes a different setpoint sequence in frozen replay. A fresh SITL run shows whether the delay also changes the mission outcome. If it does not, record that result. The experiment supports a limited conclusion about this policy, scene and delay.

### 9.5 Evaluation controls

Include a no-perturbation repeat to estimate run-to-run variation. Keep the world, policy version, initial conditions and other parameters fixed as far as possible. For multiple perturbations, test them separately before combinations. Record unsuccessful runs and missing telemetry.

---

## 10. Fidelity and validation

### 10.1 What can be verified in P0

- Coordinate and timestamp consistency on synthetic fixtures.
- Camera frames correspond to the declared simulated pose and frame.
- Baseline and perturbed policies receive the intended data.
- Metric calculations match hand-computable examples.
- Replaying an exported run reproduces the recorded comparisons.
- The published scene and model versions are documented.

### 10.2 What requires real evidence

Physical accuracy requires reference measurements from the specific aircraft and sensor configuration. Candidate measurements include mass and inertia, thrust response, drag, motor time constants, camera intrinsics and latency. Fit parameters on one data partition and evaluate on held-out flights or bench measurements. Report measurement uncertainty and operating limits.

ULog is a self-describing PX4 log format [21]. A ULog alone may lack the required independent ground truth, synchronized camera images or actuator measurements. Verify data availability and rights before using it.

### 10.3 Validation levels

- **Software checked** means tests passed for specified behavior.
- **Simulation characterized** means repeatability and modeled responses were measured.
- **Reference compared** means predictions were compared with independent measurements.
- **Real-world validated** requires a defined operating envelope, appropriate experiments and evidence beyond P0.

Do not promote a run between levels based on visual quality.

---

## 11. Interface

### 11.1 Live view

Show an external 3D observer view, actual policy camera, current mode, telemetry age and mission phase. Display connection state and simulation clock. A timeline shows perturbations and policy decisions. Make it obvious when the stream is stale or disconnected.

### 11.2 Investigation view

Select a time window and inspect original versus delivered frames, policy inputs and outputs, true versus estimated pose and the event log. Show only relationships supported by recorded evidence.

### 11.3 Comparison view

Display baseline and perturbed runs with shared time or mission-progress alignment. State the alignment method. Include outcome metrics, uncertainty warnings and the exact changed configuration. Allow independent playback when trajectories diverge.

### 11.4 Public demo

Publish a small prerecorded run bundle with interactive 3D replay and camera images. Visitors can scrub, compare and inspect without installing PX4. Clearly label prerecorded data. Live SITL requires the local runner.

### 11.5 Accessibility

Provide keyboard playback controls, labeled plots, textual metric summaries, reduced motion and a table alternative to 3D selection. Avoid status conveyed by color alone.

---

## 12. Verification and acceptance

### 12.1 Unit tests

- World-to-NED transforms and quaternion conventions.
- Timestamp mapping and out-of-order sample handling.
- Delay queue startup, bounded memory and frame identity.
- Metric calculation for known trajectories.
- Manifest validation and scenario hashing.
- Policy timeout and malformed output handling.

### 12.2 Integration tests

- Launch the pinned SITL scenario and receive valid telemetry and camera frames.
- Confirm the camera actually feeding the policy matches the recorded delivered frame.
- Compare a clean run with a single perturbation and preserve both manifests.
- Verify that no baseline samples are altered during replay.
- Confirm the browser handles stream loss and simulator restart.
- Verify that the public replay works without a simulator or network control endpoint.

### 12.3 Release gates

1. A visitor can watch and inspect the public replay.
2. A local developer can reproduce the documented SITL run.
3. All data sources have timestamps and frame definitions.
4. The camera and policy-input distinction is visible.
5. One controlled replay and one closed-loop comparison are complete.
6. The report records failures, dropped frames and known uncertainty.
7. The project makes no unsupported physical-fidelity claim.
8. The repository includes source, setup, license, asset provenance and tests.

---

## 13. Sixty-hour plan

The expanded visual delivery plan in section 27 is the current estimate. It allocates time to a compatibility gate, one authored scene, the recording bridge, browser review, a baseline policy, paired experiments and verification. The visual roadmap extends beyond the 60-hour release.

This is active engineering effort. Native dependency issues, rendering and policy integration can exceed the estimate. Prioritize actual camera-to-policy recording and replay over extra visual effects. The public prerecorded viewer remains useful if live integration needs additional work.

---

## 14. Novelty validation

Before claiming a contribution, compare the proposed workflow with Aerialist, PX4 replay, RVPlayer and Fieldproof. Build a small reproducible task where a reviewer identifies the input change, checks the policy response on matched frames, and inspects the separate closed-loop outcome.

Measure the time and correctness of that task against a baseline using ordinary logs and plots. Also record cases where the intervention fails to change the outcome. If existing software provides the same workflow, describe AeroTrace as an integration or focus on a specific interoperability improvement.

A useful portfolio result includes a short demo, an architecture diagram, a versioned experiment, independent metric checks, a limitations section and an accurate account of AI assistance. No physical flight, benchmark victory, adoption or original scientific discovery is claimed in advance.

---

## 15. Sources

1. [PX4 simulation guide](https://docs.px4.io/main/en/simulation)
2. [PX4 Gazebo vehicles and camera variants](https://docs.px4.io/main/en/sim_gazebo_gz/vehicles) and [PX4 Gazebo models](https://github.com/PX4/PX4-gazebo-models)
3. [Microsoft AirSim](https://github.com/microsoft/AirSim)
4. [Project AirSim documentation](https://iamaisim.github.io/ProjectAirSim)
5. [Cosys-AirSim](https://github.com/Cosys-Lab/Cosys-AirSim)
6. [Flightmare](https://github.com/uzh-rpg/flightmare)
7. [FlightBench](https://github.com/thu-uav/FlightBench) and [paper](https://arxiv.org/html/2406.05687v3)
8. [AvoidBench](https://arxiv.org/html/2301.07430v1)
9. [VisFly](https://arxiv.org/html/2407.14783v4)
10. [Aerialist](https://github.com/skhatiri/Aerialist) and [paper](https://dl.acm.org/doi/10.1145/3639478.3640031)
11. [PX4 system-wide replay](https://docs.px4.io/main/en/debug/system_wide_replay)
12. [PX4 failure injection](https://docs.px4.io/main/en/debug/failure_injection)
13. [RVPlayer forensic replay research](https://hongjun9.github.io/pubs/NDSS2022_RVPlayer.pdf)
14. [Browser GCS example](https://github.com/inuka199/browser-ground-control-station) and [browser PX4/Gazebo example](https://github.com/FletcherFrimpong/Drone-Simulation)
15. [Fieldproof](https://github.com/Dimitrios-Kafetzis/Fieldproof)
16. [Crazyflow paper](https://arxiv.org/html/2606.01478v1)
17. [ETH data-driven aerial dynamics](https://github.com/ethz-asl/data-driven-dynamics)
18. [Camera simulation for robot simulation](https://scispace.com/papers/camera-simulation-for-robot-simulation-how-important-are-20pg8pf8)
19. [SOUS VIDE](https://arxiv.org/html/2412.16346v2)
20. [FalconGym 2.0](https://arxiv.org/html/2510.02248v1)
21. [PX4 ULog format](https://docs.px4.io/main/en/dev_log/ulog_file_format)
22. [FLYINGTRUST](https://arxiv.org/html/2510.26588v1)
23. [PX4 macOS development setup](https://docs.px4.io/main/en/dev_setup/dev_env_mac)
24. [Gazebo ROS 2 integration](https://gazebosim.org/docs/latest/ros2_integration)
25. [Isaac Sim requirements](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html)
26. [PX4 Gazebo guide](https://docs.px4.io/main/en/sim_gazebo_gz) and [Gazebo headless rendering](https://gazebosim.org/api/sim/9/headless_rendering.html)
27. [PX4 offboard mode](https://docs.px4.io/main/en/flight_modes/offboard)

Research was targeted, not an exhaustive systematic review. Repository descriptions and papers establish related work. Their software was not independently benchmarked for this proposal.

---

## 16. Detailed visual direction

### 16.1 Target experience

The scene should read as a plausible place when viewed from the drone camera at low altitude. The visual standard is a coherent industrial inspection courtyard with believable construction, surface variation, depth cues and lighting. Every visible detail should have a reason to exist in the physical setting.

The first release should make one small area convincing across its supported viewpoints. The user should be able to move the observer camera, pause a flight and inspect details without encountering obvious floating objects, inconsistent scale, repeating texture seams or disconnected shadows.

A high-quality offline render can guide art direction. The acceptance reference for a flight experiment is the image actually emitted by the simulated camera. A beauty render made in Blender cannot establish the fidelity of that sensor stream.

### 16.2 Three levels of visual delivery

| Level | Deliverable | Scope |
|---|---|---|
| P0 | Coherent metric scene, original layout, licensed PBR materials, detailed foreground assets, stable lighting and a functioning sensor camera | Required for the first release |
| P1 | Additional lighting variants, more asset variation, camera calibration scene, richer material detail and measured rendering comparisons | Estimate after P0 |
| Research | Photogrammetry or Gaussian-splat scene, physically measured camera response, calibrated lighting and independent real-image validation | Separate work with new dependencies |

These levels describe deliverables. They do not certify photorealism or physical accuracy.

### 16.3 Visual quality principles

1. **Scale** doors, roof edges, fasteners, vents and paint markings use plausible dimensions. A metric scene ruler and known calibration object make scale inspectable.
2. **Material response** concrete, painted metal, glass, rubber and gravel respond differently to light. Avoid uniformly glossy surfaces.
3. **Variation** use a small set of real material variations, decals and geometry changes. Preserve continuity across edges and adjacent surfaces.
4. **Contact** objects meet the ground or their supports. Shadows must align with the light direction and physical placement.
5. **Depth** foreground edges, midground structures and background context have distinct silhouettes and scale cues.
6. **Consistency** a surface should retain its appearance as the camera moves. Avoid camera-facing textures that slide across geometry.
7. **Temporal stability** texture flicker, shadow shimmer and sudden level-of-detail changes can alter policy inputs. Measure and document them.
8. **Authorship** record the origin and license of assets, and distinguish original scene design from imported content.

---

## 17. Scene design specification

### 17.1 Reference world

Use a fictional, controlled industrial inspection courtyard. It contains a marked pad, one low utility building, a roof-mounted equipment area, a short service lane, retaining walls and a small collection of fixed obstacles. It is appropriate for a visual approach and hover mission.

The following dimensions are proposed authoring values. They are examples for the scene, not measured dimensions of a real location.

| Element | Proposed dimensions | Visual purpose |
|---|---|---|
| World authoring bounds | 80 m × 60 m | Includes context outside the flight area |
| Primary courtyard | 40 m × 30 m | Bounded mission area with room for camera movement |
| Utility building | 12 m × 8 m × 4 m | Main scale reference and facade detail |
| Service lane | 4 m wide | Directional visual cue and material transition |
| Marked pad | 2.5 m × 2.5 m | High-contrast visual mission feature |
| Retaining wall | 1.2 m high | Foreground parallax and occlusion |
| Rooftop equipment | 0.5–1.5 m across | Distinct visual forms for inspection views |
| Background structures | Outside the mission volume | Establish depth and horizon context |

Review the vehicle dimensions and mission clearance before using these values. Define a safe simulated flight volume as part of the test scenario. Exclude geometry outside the modeled area from claims about collision clearance.

### 17.2 Layout requirements

- Define a world origin and north or local heading convention. Place a visible origin marker in a calibration-only scene.
- Place the pad in a clear area with known center and dimensions. Give it an asymmetric orientation feature so yaw errors can be detected.
- Place the building to one side of the mission path. Avoid a path passing through the building or unseen structures.
- Include one approach with an unobstructed view and one alternative viewpoint that partially occludes the pad.
- Keep physical obstacles consistent between Gazebo collision geometry and the browser observer representation.
- Include a separate test fixture with a checkerboard or calibration target. Do not add distracting calibration markers to every public scene.
- Keep the initial scene static. Moving vegetation, traffic and people introduce additional physics and privacy concerns.

### 17.3 Spatial layers

**Near field** surfaces visible within the first few meters need actual bevels, seams, bolts, vents, trim and material breakup where their silhouettes matter.

**Mid field** building facades, roof parapets, pad markings and large equipment need clear geometry and correct texture scale.

**Far field** context can use simplified structures and a coherent horizon. Avoid placing a low-resolution backdrop where the drone can approach it closely.

Document minimum and maximum supported viewing distances. A backdrop acceptable at 50 m may fail at 2 m.

### 17.4 Asset inventory

| Asset family | P0 quantity | Detail requirements |
|---|---:|---|
| Utility building | 1 | Wall thickness, roof edge, door inset, seams and downspout |
| Door and frame | 1–2 | Separate frame, handle, hinges and a visible threshold |
| Rooftop unit | 2 | Housing, grille pattern, service panel and mounting feet |
| Pipe or conduit run | 2 | Elbows, clamps and believable attachment points |
| Pad | 1 | Real-scale paint, asymmetric mark, weathering and clean edge geometry |
| Ground | 2–3 material regions | Concrete, asphalt and gravel with scale-aware texture |
| Boundary wall | 1 system | Cap, joints and corners |
| Props | 4–8 instances | Bollards, cabinets or cones with varied placement |
| Drone exterior | 1 | Scale-matched body, arms, rotors and camera mount |
| Background | 1 small set | Simplified silhouettes and horizon context |

For P0, reuse modular assets with deliberate changes in rotation or material. Additional asset families are optional until the core camera view works.

### 17.5 Hero views

Create reference compositions for five views and retain their camera transforms.

1. **Establishing view** shows the entire courtyard and mission path.
2. **Low approach** shows ground material scale, pad paint and building parallax.
3. **Oblique facade** shows depth in the door, wall seams and attachments.
4. **Downward pad view** reveals line quality, weathering and correct dimensions.
5. **Shadowed view** exposes lighting artifacts and sensor behavior in high contrast.

Each view needs a repeatable screenshot from both the Gazebo camera or observer and the browser observer where supported. Differences must be documented.

---

## 18. Geometry and modeling pipeline

### 18.1 Source assets

Use Blender or an equivalent editable modeling tool for original geometry. Keep editable source files and a build manifest. Prefer modular dimensions that can be regenerated from scripts.

Poly Haven publishes CC0 assets under its stated license [28]. Verify the license on each selected asset and record the source URL, author where available, retrieval date and transformations. Do not assume that arbitrary online models, map imagery or photographs can be redistributed.

### 18.2 Modeling rules

- Model in meters. Apply and verify transforms before export.
- Use realistic edge radii on visible hard surfaces. Match bevel size to the object and camera distance.
- Give openings depth. A door recess should have jambs and a threshold when visible.
- Avoid a single flat textured plane for foreground objects with strong silhouettes.
- Use smooth shading and explicit hard edges appropriately. Inspect normals and backface behavior.
- Place pivots intentionally for animated components.
- Remove internal geometry that is never visible or relevant to collision.
- Check for nonmanifold or degenerate geometry where the export or collision representation requires it.
- Keep object names stable for scene manifests and visual diagnostics.

### 18.3 Visual and collision representations

Maintain separate representations with shared transforms.

**Visual meshes** carry detail, materials and texture coordinates. **Collision meshes** use simple, validated primitives or simplified geometry suitable for the physics engine. A grille can be visually detailed while its collision surface is a simple box.

The collision model must capture the obstacles used in evaluation. Record any approximation and compare bounds. Never count a decorative visual mesh as an obstacle unless the physics and evaluation models include it.

### 18.4 Level of detail

Define near, mid and far representations for assets that require them. Preserve the silhouette and material identity across transitions. Avoid changing the policy-camera image during an experiment unless level-of-detail behavior is a documented part of that experiment.

Browser LOD and Gazebo rendering behavior may differ. For P0, fixed asset variants are acceptable and easier to reproduce. Add dynamic LOD only after measuring a performance problem.

### 18.5 UVs and texture density

- Unwrap hero assets with sufficient resolution for the closest supported camera distance.
- Use consistent texel density within each material family.
- Use physically scaled tiling for large walls and ground.
- Add unique decals at high-attention points such as the pad edge, building corners and service labels.
- Inspect seams at grazing angles and in motion.
- Avoid baked directional shadows in base color when the scene uses dynamic lighting.
- Record texture scale and expected real-world size in the material manifest.

### 18.6 Export

glTF supports a metallic-roughness material workflow and Blender documents its export conventions [29, 30]. Export a browser-ready GLB plus the native Gazebo asset representation verified against the installed renderer. glTF is an interchange format. Material extensions, shader nodes and texture channels may require explicit conversion.

Validate each asset with a scale marker, orientation test and a material swatch. Do not assume a successful GLB import proves the Gazebo camera renders the same material.

---

## 19. Materials and surface realism

### 19.1 Material contract

For each material, record

- Base color and source color space.
- Roughness and its interpretation.
- Metalness where applicable.
- Tangent-space normal map and orientation convention.
- Ambient occlusion map when supported.
- Optional height or displacement map and its real-world scale.
- Texture repeat size in meters.
- License, source and any modifications.
- Renderer-specific fallback if a channel is unsupported.

The Khronos PBR guide explains the metallic-roughness model [30]. SDFormat provides material definitions and example PBR mappings [31]. Confirm which maps the installed Gazebo renderer actually consumes.

### 19.2 Material library

| Surface | Required visual characteristics | Avoid |
|---|---|---|
| Cast concrete | Fine pores, broad tonal variation, joints, slight edge wear | Uniform gray with exaggerated bump |
| Asphalt | Fine aggregate, subtle patches, worn edges | Oversized repeating pebbles |
| Gravel | Varied grain scale and color, contact with borders | Flat high-contrast noise |
| Painted steel | Coherent paint layer, roughness variation, edge wear in plausible locations | Treating all painted metal as bare metal |
| Bare aluminum | Directional machining where visible, controlled highlights | Chrome-like reflections on every surface |
| Rubber | Dark but readable diffuse response, subtle texture | Pure black and excessive gloss |
| Pad paint | Slight roughness difference, chipped edges and clear silhouette | Random scratches that obscure the marker |
| Glass | Plausible frame and reflectance, optional simplified opaque fallback | Transparent surfaces with no consistent depth behavior |
| Vegetation | Limited fixed planters with varied silhouettes if included | Dense animated foliage before camera integration works |

### 19.3 Authoring workflow

1. Select a licensed source material or generate an original one.
2. Normalize physical scale and remove lighting baked into base color where practical.
3. Prepare base-color, roughness and normal channels at the required resolution.
4. Check normal-map orientation with a directional-light test.
5. Produce a low-cost version for the browser and camera rendering if needed.
6. Apply the material to a reference swatch and a real scene asset.
7. Review under at least two light angles and at near and mid distances.
8. Record asset provenance and exported file hashes.

### 19.4 Color management

Track the color space of every texture. Base-color images commonly need sRGB decoding; data maps such as normals and roughness must be treated as data. Three.js documents its color-management pipeline [32]. Test known swatches across renderers.

Choose and document exposure and tone-mapping settings. Blender's AgX and other view transforms affect displayed appearance [33]. A Blender render and Gazebo image may use different pipelines, so compare them using a reference chart rather than assuming matching numbers produce identical images.

### 19.5 Fine detail and decals

Use geometry for silhouette-changing details. Use normal maps for small surface relief and decals for localized markings. Add dust or wear according to location and construction, such as slightly darker drainage edges and worn pad paint. Avoid random wear on every object.

All signs and labels must be original or licensed. Avoid real addresses, serial numbers or identifiable facility markings in the public scene.

---

## 20. Lighting, shadows and atmosphere

### 20.1 P0 lighting

Use a stable directional sun, a documented ambient contribution and a coherent sky appearance. Choose sun direction so the approach reveals building depth without hiding the pad in every frame.

Store light transforms, intensities and renderer settings in the scene manifest. Where a renderer uses different intensity units, calibrate visually against reference swatches and record the conversion. Do not assume numeric values are portable between engines.

### 20.2 Shadows

- Align all shadows with the documented light direction.
- Tune shadow range and resolution for the bounded mission volume.
- Inspect acne, peter-panning, aliasing and flicker during camera movement.
- Use contact shadows or carefully baked ambient occlusion where supported.
- Keep baked lighting compatible with the selected sun direction.
- Avoid expensive shadow features that change the simulated camera rate without being recorded.

Gazebo documents light-map workflows [34]. Baked lighting is useful for static geometry when supported by the selected renderer. It must remain consistent with dynamic objects and lighting changes.

### 20.3 Lighting variants

**Daylight** is the required reference. **Overcast** can be a P1 variant with softer contrast. **Low sun** can test long shadows and glare. **Dusk** requires a separate exposure and noise review.

For each variant, record its settings and compare the same camera poses. Do not change multiple lighting variables while describing the result as a single-factor experiment.

### 20.4 Environment maps

A licensed HDR environment can support plausible reflections in renderers that implement image-based lighting. Verify support in each target engine. A background sky texture alone does not provide physically correct lighting or reflections. Poly Haven documents HDR asset standards and licensing [28, 35].

### 20.5 Atmosphere

Start with clear air. Add bounded haze or fog only after checking how it affects depth cues and sensor images. Record visibility and the approximation used. Rain, wet surfaces and snow need separate material and sensor models and remain optional. Avoid claiming a weather simulation from a decorative overlay.

### 20.6 Visual calibration scene

Create a small separate scene containing a neutral gray patch, a color chart, a matte sphere, a metal sphere, a stepped depth target and a scale ruler. Use known camera poses to inspect exposure, color, shadows and projection. This fixture helps identify renderer differences before debugging an AI policy.

---

## 21. Camera and sensor realism

### 21.1 Camera model

Specify image width and height, horizontal or vertical field of view, focal parameters, principal point, distortion model, sensor-to-body transform, update rate, image encoding and timestamp convention.

For a pinhole camera with square pixels and a centered principal point, the horizontal focal length in pixels can be derived as fx = width / (2 tan(horizontal FOV / 2)). Use the actual camera calibration parameters when available. Do not apply this simplified formula to arbitrary lenses without checking assumptions.

ROS CameraInfo describes intrinsic, distortion and projection parameters [36]. SDFormat defines camera and distortion configuration [37]. Verify the behavior supported by the installed Gazebo version.

### 21.2 Proposed P0 camera

| Parameter | Starting target | Verification |
|---|---|---|
| Resolution | 640 × 480 | Confirm actual output dimensions and pixel format |
| Frame rate | 20 Hz target | Measure delivered rate and dropped frames |
| Field of view | Approximately 70° horizontal | Verify projection using known target corners |
| Mount | Fixed body-relative transform | Verify axes and pose with a calibration scene |
| Distortion | Disabled in baseline | Enable only after a tested implementation |
| Exposure | Fixed baseline settings | Record engine behavior and image histogram |
| Noise | Disabled in baseline | Add documented perturbations in separate trials |

These are starting settings for a fictional sensor. A real-camera match requires measured intrinsics, extrinsics, exposure and timing.

### 21.3 Sensor image path

The policy consumes the image generated by the Gazebo camera, after any recorded transformation. Preserve the raw frame identity and delivered frame identity. Store capture time, delivery time, resolution, encoding, transformation parameters and a content hash where practical.

The browser observer view may be prettier or simpler than the sensor view. Label it as an observer rendering. Never substitute the observer image for the policy frame without recording that change.

### 21.4 Timing effects

Model delay with a bounded queue indexed by capture time. Define startup behavior explicitly when no sufficiently old frame exists. Record frame age at policy invocation. Handle paused simulation time and out-of-order delivery.

A delay in a software queue is an approximation of one timing effect. It does not reproduce all physical camera exposure, transport and processing delays.

### 21.5 Image degradation

P0 supports Gaussian blur and bounded frame delay. Record kernel or sigma, boundary handling, frame age and operation order. Keep a clean baseline.

P1 can explore noise, exposure changes, quantization, dropped frames, rolling shutter and lens distortion. Each needs a separate model and tests. Do not describe a digital brightness adjustment as physically accurate low-light sensing.

### 21.6 Depth and segmentation

Depth and segmentation are P1 diagnostics. If added, document whether depth is optical-axis depth or ray range, the units and invalid values. Align sensor frames by timestamp and extrinsics. Label simulator truth masks as privileged data and exclude them from a vision-only policy.

### 21.7 Camera validation

Use known 3D points projected onto the image and compare predicted pixel locations with observed calibration targets. Test image orientation, focal length, principal point and distortion separately. Store residuals and uncertainty. A visually pleasing image can still fail projection checks.

---

## 22. Renderer choices and fidelity boundaries

### 22.1 Gazebo as sensor authority

Gazebo provides camera sensors and rendering integrations. The Harmonic feature comparison documents camera distortion and noise support [38]. Check the installed version's support for the exact material and sensor settings used.

Use a small material test scene before authoring the full courtyard. Verify base color, normal maps, roughness, shadows and actual camera output. Rendering options and GPU support can differ between platforms. PX4 documents renderer selection and platform issues [26].

### 22.2 Browser observer

Three.js provides physically based materials and a glTF loader [39, 40]. Use the observer for camera navigation, trajectory overlays, timeline selection and comparing runs. Keep geometry and transforms sourced from the shared scene description.

The browser is not an independent source of flight truth. If a simplified mesh or material differs from Gazebo, expose a scene-version label and a fidelity warning. WebGL is the baseline; WebGPU is an optional enhancement with a tested fallback [41].

### 22.3 Unreal alternative

Unreal-based AirSim variants already provide advanced visual simulation [3–5]. A future backend could be attractive for high-end lighting or richer environments. Evaluate operating-system support, GPU requirements, asset rights, frame timing and the camera interface before committing.

An Unreal observer rendered separately from Gazebo does not automatically supply the policy's camera. To use Unreal as the sensor renderer, build and validate a synchronized pose, scene and timestamp bridge. Account for latency and any difference between rendering and collision geometry.

### 22.4 Photogrammetry and Gaussian splats

Research such as SOUS VIDE and FalconGym 2.0 explores photorealistic visual drone simulation using Gaussian splats [19, 20]. These are promising options for future scene capture.

A splat representation can reproduce captured appearance but may contain baked lighting, view-dependent effects, holes or artifacts outside the capture trajectory. It does not inherently provide collision geometry, physical materials or correct relighting. A separate geometric model and validation are required.

For a future captured scene, collect only authorized imagery. Record camera calibration, capture coverage, reconstruction version and permission to redistribute. Evaluate held-out views and compare depth or geometry against independent references. Keep people, license plates and private details out of public assets.

### 22.5 Fidelity comparison protocol

Compare candidate renderers using identical camera intrinsics, world geometry, poses and lighting assumptions where possible. Measure projection consistency, image latency, delivered frame rate and policy-output differences. Report unavoidable renderer differences.

A pixel similarity metric is sensitive to alignment and exposure. Use it alongside geometric checks and visual review. Real-image comparisons require a matched reference and a clearly stated measurement procedure.

---

## 23. Performance and asset budgets

### 23.1 Initial budgets

These are engineering targets to test, not measured performance claims. Adjust them after profiling the actual Mac and browser.

| Resource | Initial target |
|---|---|
| Browser observer | 30 frames/s at a typical laptop viewport |
| Policy camera | 20 frames/s at 640 × 480 |
| Public replay download | Under 50 MB for the default example |
| Browser scene geometry | Start below 500,000 visible triangles |
| Hero textures | Up to 2K where justified |
| Background textures | Usually 512–1K |
| Local bridge | Bounded queues with explicit dropped-frame counters |
| Interaction | Playback controls remain responsive during recording |

A single uncompressed 2048 × 2048 RGBA texture occupies about 16 MiB before mipmaps. Several maps per material can dominate GPU memory. Measure actual resident usage and use compressed formats only when supported by the target pipeline.

### 23.2 Profiling

Record CPU and GPU frame times, camera delivery rate, bridge latency, memory use, dropped frames and simulation real-time factor. Gazebo can slow physics to satisfy sensor updates, depending on configuration and compute capacity [42]. A smooth observer does not prove real-time simulation.

Profile the sensor-only run, observer-only run and combined run. Record the hardware, software versions, resolution and scene hash. Prefer percentile frame times over an average alone.

### 23.3 Quality presets

- **Low** reduced texture resolution and shadow cost while retaining scene geometry.
- **Standard** the reference preset for public demonstration and policy tests.
- **High** optional visual enhancements after profiling.

The reference experiment must pin its sensor-rendering preset. Changing a visual preset can change AI inputs and invalidates a comparison unless that change is the experimental variable.

### 23.4 Compression and streaming

Three.js GLTFLoader supports optional decoders for certain compressed assets [40]. Add compression only after verifying decoder compatibility and load times. Keep source assets separate from generated release assets. Record the optimizer version and compare geometry and appearance before publishing.

For video, retain timestamps and frame IDs through encoding. Compression can alter policy inputs. Record raw or lossless policy frames when exact replay is required; use a separate compressed stream for the observer.

---

## 24. Scene data and reproducibility

### 24.1 Proposed repository layout

- scene/source holds editable models and scene authoring files.
- scene/assets holds generated visual and collision assets.
- scene/worlds holds versioned Gazebo world descriptions.
- scene/materials holds textures and material manifests.
- scene/calibration holds calibration targets and reference poses.
- scene/manifests holds units, transforms, licenses and hashes.
- web/public/scenes holds browser-ready assets generated from the same scene definition.
- tests/scene holds geometry, material and camera regression fixtures.

Keep large editable assets and generated binaries under an explicit storage policy. Do not commit files with unclear redistribution rights.

### 24.2 Canonical scene manifest

The manifest includes scene ID, schema version, units, coordinate frame, object IDs, mesh and material references, transforms, collision shapes, lighting, camera poses, renderer preset and asset hashes.

Use a single source of transforms for Gazebo and the browser. A build step can generate SDF and browser scene data from the manifest. Validate that generated object IDs remain stable across versions.

### 24.3 Asset attribution record

For each asset record the source, author if required, license, retrieval date, original file hash, modification steps and generated outputs. Include a notice when a source requires attribution. Reject unknown licenses from release builds.

### 24.4 Scene versioning

A geometry, material, lighting or camera change can alter observations. Increment the scene revision or content hash for each change. The experiment manifest records the exact revision and rendering settings.

### 24.5 Browser and Gazebo consistency

Test known world points and object bounds in both renderers. Compare projected marker corners from a reference pose. Record visual differences caused by material interpretation or lighting. Shared geometry is necessary for consistency and does not guarantee pixel-identical rendering.

---

## 25. Physical realism and scene interaction

### 25.1 Vehicle model

Start from the version-pinned PX4 X500 model and document its source [2]. Inspect mass, inertia, rotor placement, motor model, drag assumptions and sensor transforms. Do not silently change the vehicle model while improving the exterior mesh.

The external drone mesh is a visual representation. Changing propeller appearance does not validate thrust or motor dynamics.

### 25.2 Motion and actuation

Keep PX4 and Gazebo responsible for simulated vehicle behavior. Record commanded versus measured states, mode changes and actuator information where available. Identify which parameters come from documentation, assumptions or measurements.

A more accurate model may need measured thrust curves, motor response, battery effects and aerodynamic drag. These are separate identification tasks requiring suitable data. Validate against held-out measurements before asserting improved real-flight fidelity.

### 25.3 Wind and environment

P0 uses a documented baseline environment. P1 may add a bounded wind model with recorded direction and time history. A generic wind field cannot reproduce building wake or turbulence without additional modeling and validation.

Keep visual weather and physical wind separate unless a model explicitly couples them. A swaying prop or fog layer does not prove the vehicle experienced a corresponding force.

### 25.4 Collision and clearance

Use explicit collision objects for structures and terrain. Verify known contact cases with simple fixtures. Report the geometry coverage and minimum-distance calculation method. If a scene uses approximate colliders, annotate the clearance result accordingly.

### 25.5 Rotor visualization

A browser rotor animation may be decorative. If rotor speed is estimated or unavailable, label the animation accordingly. Do not use visual rotation as a measurement of RPM or thrust. Camera-visible motion blur requires a separate exposure model.

---

## 26. Visual acceptance tests

### 26.1 Static checks

- All referenced assets exist and have an approved license record.
- Scene dimensions, object transforms and coordinate conventions are valid.
- No visible floating props, inverted normals or obvious open seams in reference views.
- The pad has a known size and orientation.
- Collision bounds agree with the documented visual approximation.
- Material swatches render with expected channel behavior in each engine.

### 26.2 Motion checks

- A reference camera path shows no severe texture shimmer or geometry popping.
- Shadows move consistently with the scene and camera.
- Camera frames preserve orientation and timestamp identity.
- The observer and camera agree on the position of known objects within stated tolerances.
- A degraded stream is clearly labeled and remains reproducible.

### 26.3 Camera checks

- Project known calibration corners into the image.
- Measure reprojection residuals against observed corners.
- Check the image orientation and optical frame.
- Measure actual frame interval and delivery age.
- Flag missing or repeated frames.
- Record the renderer, camera parameters and exposure settings.

### 26.4 Review checklist

Capture the five hero views and inspect them at full resolution and in motion. Review the actual policy camera alongside the observer. Record defects and whether they affect the mission. A screenshot-only review cannot establish temporal stability.

### 26.5 Real-world comparison

If independent reference imagery becomes available, use matched camera poses and a documented calibration procedure. Partition calibration and evaluation data. Report geometry, color and timing errors separately. Any numerical threshold must be justified by the intended task and measurement uncertainty.

---

## 27. Estimated delivery scope

The full PRD is larger than 60 hours. The 60-hour target below is a tightly scoped release using the existing PX4/Gazebo stack and suitable licensed assets. It assumes the local environment works after a short compatibility check. Section 34 contains the revised uncertainty estimate, section 35 specifies the first-release feature contract, and section 36 contains the expansion backlog.

| Work package | Target | Completion gate |
|---|---:|---|
| Native compatibility, camera and telemetry proof | 8 h | Live camera and pose sources with one SITL run |
| Courtyard and material pipeline | 10 h | One scene using reusable licensed assets |
| Bridge, recording and frame alignment | 10 h | Raw and delivered frames linked to telemetry |
| Browser observer and replay | 9 h | Scrubbable scene, camera and plots |
| Policy baseline and mission | 9 h | Visual controller, adapter and simulated mission |
| Perturbations and paired analysis | 7 h | Frozen-input comparison and one closed-loop rerun |
| Verification, documentation and deployment | 7 h | Tests, source manifest and public prerecorded demo |
| **Target** | **60 h** | Conditional estimate |

The visual budget assumes suitable reusable assets. Custom modeling of every object, photogrammetry, a new physics engine or physical calibration require separate work. A learned policy is an optional extension after the visual baseline works.

### 27.1 Decision gates

**At the compatibility gate** establish that native camera frames and telemetry can be collected. If this fails, report the blocker and scope a recorded-data prototype separately. A recorded prototype does not meet the live-integration gate.

**At the scene gate** review actual sensor images and observer views. Fix scale, material and lighting issues before adding props.

**At the replay gate** verify time-aligned playback and correct coordinate transforms.

**At the experiment gate** complete a matched comparison and record nondeterminism and failures.

**At release** publish only verified capabilities. Actual effort may exceed the target.

### 27.2 Deferred visual ambitions

- Fully photorealistic city-scale scenes and real-time path-traced policy images.
- Physically measured lens and sensor response.
- Photogrammetric capture and Gaussian-splat reconstruction.
- Dynamic weather, traffic, vegetation, glass and volumetric effects.
- Unbounded asset streaming and a multi-world editor.
- Real-aircraft validation across a broad flight envelope.

Each item needs its own technical design, hardware assessment and estimate.

---

## 28. Expanded research references

28. [Poly Haven asset license](https://polyhaven.com/license) — terms for its textures, models and HDRIs.
29. [Blender glTF export documentation](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html) — material channels and export conventions.
30. [Khronos physically based rendering guide](https://www.khronos.org/gltf/pbr) — metallic-roughness materials and texture semantics.
31. [SDFormat material specification](https://github.com/gazebosim/sdformat/blob/main/sdf/1.9/material.sdf) and [PBR example](https://github.com/gazebosim/sdformat/blob/main/test/sdf/material_pbr.sdf).
32. [Three.js color management](https://threejs.org/manual/pages/color-management.html) — input and working color spaces.
33. [Blender displays and views](https://docs.blender.org/manual/en/latest/render/color_management/displays_views.html) — view transforms and tone mapping.
34. [Gazebo light maps](https://gazebosim.org/api/rendering/9/lightmap.html) — baked lighting workflow.
35. [Poly Haven HDRI standards](https://docs.polyhaven.com/en/technical-standards/hdris) — source and exposure quality.
36. [ROS CameraInfo](https://docs.ros.org/en/rolling/p/sensor_msgs/msg/CameraInfo.html) — camera calibration fields.
37. [SDFormat sensor specification](https://sdformat.org/spec/1.12/sensor) — sensor and camera options. Check the version supported by the installed simulator.
38. [Gazebo Harmonic feature comparison](https://gazebosim.org/docs/harmonic/comparison) — supported sensor and rendering features.
39. [Three.js MeshStandardMaterial](https://threejs.org/docs/pages/MeshStandardMaterial.html) — PBR material controls.
40. [Three.js GLTFLoader](https://threejs.org/docs/pages/GLTFLoader.html) — glTF loading and optional decoders.
41. [WebGPU compatibility](https://developer.mozilla.org/en-US/docs/Web/API/WebGPU_API) and [Three.js WebGPU renderer](https://threejs.org/docs/pages/WebGPURenderer.html).
42. [Gazebo performance metrics](https://get.gazebosim.org/tutorials?cat=tools_utilities&tut=performance_metrics) — sensor rates and real-time factor.
43. [Blender render baking](https://docs.blender.org/manual/en/latest/render/cycles/baking.html) — baking material and geometric detail.
44. [Blender decimation](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/decimate.html) — mesh simplification.
45. [Gazebo rendering libraries](https://gazebosim.org/libs/rendering) — rendering architecture and platform development.

---

## 29. Reference scene blueprint

### 29.1 Coordinate plan

Use a local metric world with Z up. The following proposed coordinates are an authoring fixture for implementation and tests. Check flight clearance against the pinned vehicle before running it.

| Object | Center or reference pose | Dimensions or role |
|---|---|---|
| Context ground | (0, 0, 0) | 80 × 60 m, flat reference surface |
| Courtyard | (0, 0, 0) | 40 × 30 m, bounded primary area |
| Utility building | (0, 10, 0) at footprint center | 12 × 8 m footprint, 4 m high |
| Inspection pad | (8, 0, 0) | 2.5 × 2.5 m marked square |
| Service lane | Along the west side | 4 m wide material region |
| Wall system | Courtyard perimeter | 1.2 m high with segmented caps |
| Camera calibration board | Separate fixture | Known corner coordinates and dimensions |
| Visual approach start | (6, −0.8, 4) | Proposed near-pad start for a downward camera |
| Hover goal | (8, 0, 3) | Hold above pad within a defined tolerance |

The world pose is a planning convention. The bridge must transform it to the actual simulator and PX4 local frames. A visual approach starting far outside the downward camera's field of view cannot assume the pad is visible. A longer waypoint acquisition phase can use explicitly declared navigation inputs before the visual phase begins.

### 29.2 Camera composition

Use a downward-facing camera for the marked-pad visual phase. The initial PX4 camera model may need a fixed mount transform or a custom SDF variant. Verify optical axis and projected pad corners with a calibration fixture.

Use separate observer cameras for the establishing shot, low approach, oblique facade and roof views. These views show the scene's 3D quality. Only the actual mounted sensor frames count as policy inputs.

Record the following compositions in a reference manifest.

- **Establishing** a three-quarter view from outside the flight volume showing the pad, building and material transitions.
- **Ground detail** a low oblique view showing concrete joints, paint, texture scale and contact shadows.
- **Facade detail** a view showing door recesses, hardware, wall thickness and attached conduits.
- **Policy camera** the actual downward sensor view at the start and goal, with projected pad corners.
- **Contrast stress** a view crossing the sunlit and shadowed regions, with exposure and frame timing recorded.

The default observer and sensor images need not be identical. The interface must label which one is shown.

### 29.3 Building construction

Model the utility building as a set of reusable parts.

- Exterior shell with wall thickness and a coherent roof slab.
- Parapet and coping with corner pieces.
- Door openings with recessed jambs and distinct thresholds.
- Hinges and handles attached to the door rather than floating nearby.
- Expansion joints spaced consistently across the facade.
- A downspout connected to roof drainage and terminating plausibly near the ground.
- Conduits with elbows, clamps and mounting brackets.
- Two rooftop units with mounting feet, service panels and grille geometry or baked detail.
- A modest base trim and local weathering where water or handling would plausibly affect the surface.

Preserve the silhouettes visible from the supported camera distances. Tiny screws can use baked normal detail when their geometry would be subpixel. Use actual geometry for roof lips, handles and openings that alter shadows or occlusion.

### 29.4 Ground construction

Build the ground as a small set of overlapping, explicitly layered regions.

1. A base terrain mesh establishes the collision surface.
2. Concrete and asphalt regions have real-world texture scales and coherent edges.
3. Joints follow plausible construction patterns and do not repeat identically across every tile.
4. Pad paint is a thin visual layer with a small offset to prevent z-fighting.
5. Drainage grates and gravel borders are modeled where they contribute depth cues.
6. Local decals add controlled variation without obscuring mission features.

Avoid coplanar surfaces and arbitrary material noise. Keep the authoritative collision geometry independent of decals.

### 29.5 Props and variation

Use a small library of bollards, cabinets, service cones and roof equipment. Place them according to functional relationships. Vary rotation, wear and placement within plausible limits. Avoid repeating a recognizable object in the same orientation at regular intervals.

Props that can affect the simulated flight need colliders and stable IDs. Decorative objects without collision must be visibly identified in debug mode. Keep the initial flight corridor clear of ambiguous decoration.

### 29.6 Acceptance

A reviewer should be able to inspect the same scene from the five compositions and identify no floating parts, obviously incorrect scale, accidental texture repetition or inconsistent shadows. Report defects in a scene checklist with the view ID and a screenshot. The task is a visual review of a bounded scene, not a guarantee of photographic equivalence.

---

## 30. Concrete asset production workflow

### 30.1 Asset manifest

Each asset entry should contain an ID, source URL, license, original file hash, units, coordinate convention, visual mesh path, collision mesh path, material IDs, bounds, pivot, supported renderers and modification notes. Include explicit attribution requirements and redistribution status.

### 30.2 Blender production steps

1. Establish the scene scale and origin with a one-meter reference object.
2. Block out the courtyard using simple meshes and verify flight clearance.
3. Build hero assets at their actual dimensions with deliberate pivots.
4. Add bevels and weighted or custom normals where appropriate.
5. Unwrap UVs and verify texel density with a checker pattern.
6. Bake high-frequency detail into normal or other supported maps where it reduces runtime geometry. Blender documents baking workflows [43].
7. Simplify distant meshes while checking silhouettes. Blender's Decimate modifier can help, but the result needs visual review [44].
8. Export glTF for the browser and the supported Gazebo representation.
9. Generate or author SDF materials and collision shapes explicitly.
10. Run the scale, material and camera fixtures before accepting the asset.

### 30.3 Cross-renderer material test

Create a scene containing a matte concrete block, painted steel panel, bare metal sphere, textured asphalt plane and a marked reference square. Render each under the same documented light direction.

Inspect base color, roughness response, normal direction, apparent scale and shadow placement in Gazebo and the browser. Record differences. Keep a fallback material for unsupported channels. Do not tune one renderer's material to hide a coordinate or lighting error in another.

### 30.4 SDF material example

The following is an illustrative fragment for a visual material. Resolve the texture paths through the actual model or world resource configuration and verify them with the installed SDFormat and renderer versions. The Gazebo SDFormat test fixture is the reference for these element names [31].

```xml
<material>
  <diffuse>0.55 0.54 0.51 1</diffuse>
  <pbr>
    <metal>
      <albedo_map>materials/concrete_albedo.png</albedo_map>
      <normal_map type="tangent">materials/concrete_normal.png</normal_map>
      <roughness_map>materials/concrete_roughness.png</roughness_map>
      <metalness>0.0</metalness>
      <roughness>0.8</roughness>
    </metal>
  </pbr>
</material>
```

The numeric values are illustrative starting points. Check whether the renderer multiplies scalar and map values, and confirm the actual result using the swatch fixture.

### 30.5 Texture resolution policy

Allocate texture resolution according to projected screen coverage. A distant wall rarely needs the same resolution as a pad that fills the camera frame. Use mipmaps and anisotropic filtering where supported. Inspect grazing views for shimmer.

Keep source textures at their licensed original resolution, then produce target-specific derivatives. Avoid shipping large unused source files in the browser replay. Document the derived file hashes and compression settings.

### 30.6 Asset acceptance

An asset is accepted when its scale, orientation, materials, source rights and collision bounds are checked. Capture a reference image with the actual renderer. Reject missing texture paths, inverted normals and undocumented materials in automated validation where possible.

---

## 31. Visual experiment matrix

| Experiment | Fixed factors | Changed factor | Output |
|---|---|---|---|
| Reference daylight | World, camera, policy and initial state | None | Baseline images and trajectory |
| Blur sweep | World, camera and baseline frames | Gaussian blur strength | Frozen-policy output changes |
| Delay sweep | World, camera and policy | Delivery delay | Frame age and decision timing |
| Low-sun preview | Geometry, camera and policy | Documented lighting preset | Image and mission outcome comparison |
| Material regression | Geometry, camera and lighting | One material revision | Reference images and policy differences |
| Render preset check | Scene and camera | Sensor rendering preset | Latency, image differences and outcome |

The first three experiments are P0 candidates. The remaining rows require separate validation and time. Reuse the same captured input sequence for frozen-input comparisons. Closed-loop runs can diverge and must retain separate timelines.

### 31.1 Visual regression artifacts

For every reference view save the scene hash, renderer version, camera transform, camera parameters, lighting preset and image. Use image differences to detect unexpected changes, with tolerances calibrated to the actual renderer and hardware.

A pixel difference can arise from exposure, antialiasing or a different GPU. Inspect geometric landmark positions and material swatches alongside image statistics. No single similarity score proves photorealism.

### 31.2 Visual quality rubric

Review each view against five dimensions.

- **Geometry** correct scale, believable assembly and appropriate silhouettes.
- **Materials** plausible response to changing light and realistic texture scale.
- **Lighting** coherent direction, contact and contrast.
- **Motion** stable textures, shadows and level-of-detail behavior.
- **Sensor consistency** correct camera projection, frame timing and image identity.

Record pass, needs work or unsupported for each dimension with evidence. A visual pass remains separate from flight-dynamics validation.

---

## 32. Future high-fidelity paths

### 32.1 Photogrammetric scene

A later version could reconstruct a permitted real site from calibrated imagery. Capture overlapping viewpoints, estimate camera poses, reconstruct geometry and inspect coverage. Remove private details, verify scale with independent measurements and document uncertainty. Build simplified collision geometry separately.

Compare held-out viewpoints against reference images. Evaluate the reconstructed scene only inside its supported view envelope. Retain the original synthetic scene as a reproducible baseline.

### 32.2 Gaussian-splat appearance layer

A splat renderer could improve captured appearance for supported viewpoints. Research on visual drone simulation using splats provides relevant precedent [19, 20]. Evaluate rendering latency, camera consistency, memory use and failure outside the capture volume.

A splat representation cannot be assumed to provide a watertight collision surface. Use a separately validated geometric representation. Relighting, moving objects, reflections and depth may require additional models. Compare the exact camera frames used by the policy.

### 32.3 High-end rendering backend

An Unreal-based backend can be evaluated for more demanding image quality. Its acceptance requires synchronized world state, camera extrinsics, timestamps and a measured bridge delay. Confirm supported hardware and operating systems before selecting it.

Run the same scene and camera path in both backends where possible. Compare projection, image delivery rate, policy output and closed-loop behavior. A prettier observer image alone does not establish improved policy fidelity.

### 32.4 Measured camera and aircraft models

Use authorized reference data from a known camera and aircraft. Estimate parameters on calibration data, then evaluate on held-out sequences. Report camera reprojection, latency, trajectory and state-estimation residuals with uncertainty and operating limits.

A flight log without independent position reference cannot establish absolute position accuracy. Physical validation requires suitable measurements and a documented test protocol.

### 32.5 Prioritization

The highest-value expansion after P0 is a second independently validated scene or sensor configuration that tests whether the workflow generalizes. Add more expensive renderers only when a measured limitation affects the task. Maintain a reproducible baseline and publish the cost of each fidelity increase.

---

## 33. Starter asset shortlist

These are candidate sources for the fictional courtyard. Verify the license and actual downloaded files before incorporating them. The Poly Haven license currently describes its assets as CC0 [28]. The links below are sourcing suggestions. No assets have been downloaded, assembled or tested as part of this PRD.

| Candidate | Intended use | Review before use |
|---|---|---|
| [Concrete Floor 02](https://polyhaven.com/a/concrete_floor_02) | Local worn concrete or a weathered service edge | Its visible wear may be too strong for the pad. Compare with cleaner variants. |
| [Concrete Wall 007](https://polyhaven.com/a/concrete_wall_007) | Utility facade material | Check physical repeat scale and visible seams. |
| [Asphalt 04](https://polyhaven.com/a/asphalt_04) | Service lane | Check aggregate size and roughness at camera distance. |
| [Gravel Ground 01](https://polyhaven.com/a/gravel_ground_01) | Small drainage or border region | Use geometry at the edge where a flat texture loses depth. |
| [Utility Box 01](https://polyhaven.com/a/utility_box_01) | Optional courtyard prop | Check geometry count, pivot, dimensions and material export. |
| [Overcast Industrial Courtyard](https://polyhaven.com/a/overcast_industrial_courtyard) | Optional browser environment-light reference | Verify renderer support and horizon alignment. The Gazebo sensor needs its own tested lighting configuration. |

The pad, door layout, building assembly, signs and scene arrangement should be original. A small asset library with a coherent art direction is more useful than an assortment of unrelated high-resolution models.

### 33.1 Procurement checklist

- Download only the maps and mesh variants actually used.
- Record the asset page, license, author, retrieval date and original hash.
- Check the source's stated scale and channel conventions.
- Inspect geometry and material maps in Blender before exporting.
- Verify that each derived asset carries the required notices.
- Reject any asset with unclear rights or missing provenance.
- Keep large source files outside the public replay package while retaining a reproducible build path.

### 33.2 Detail by projected size

A 1 cm feature at 4 m subtends approximately 0.14° under the small-angle approximation. With a 640-pixel-wide, 70° horizontal field of view, a centered feature of that size projects to roughly one pixel. Its visibility depends on orientation, sampling and contrast. Modeling every bolt as geometry may add cost without making the policy image more informative.

For a pinhole model, projected feature size is approximately focal length in pixels multiplied by feature size and divided by camera-space depth. Use this estimate to decide which details need geometry, which can be baked, and which are invisible at the supported camera distance.

### 33.3 Visual sign-off order

1. Confirm world scale and camera orientation using plain geometry.
2. Confirm major silhouettes and collision bounds.
3. Apply one material at a time and verify the sensor image.
4. Add sun, ambient light and shadow settings.
5. Add localized wear and markings.
6. Review motion and temporal stability.
7. Measure camera delivery and rendering cost.
8. Freeze the scene hash for paired experiments.

A change at any stage can alter the camera stream. Re-record reference frames when the scene or renderer changes.

---

## 34. Effort uncertainty and decision gates

The 60-hour number is a planning target for a narrow first release. It is not a verified duration. The full document includes research and future capabilities that exceed that budget. Count active engineering work by one agent, including debugging, test runs, asset preparation and documentation. Machine waiting time and human intervention should be recorded separately. No claim is made about subscription credit eligibility.

| Package | Optimistic | Difficult | Main uncertainty |
|---|---:|---:|---|
| Native compatibility and sensor proof | 6 h | 12 h | OS, simulator versions and camera transport |
| Courtyard and materials | 8 h | 18 h | Asset conversion and renderer differences |
| Bridge and aligned recording | 8 h | 16 h | Timestamp domains and frame transport |
| Browser observer and replay | 7 h | 14 h | Transform correctness and playback performance |
| Policy baseline and mission | 7 h | 18 h | Closed-loop stability and integration |
| Perturbations and paired analysis | 5 h | 12 h | Reproducibility and metric definitions |
| Verification and handoff | 6 h | 12 h | Cross-machine setup and packaging |
| Total range | 47 h | 102 h | Informal bounds, not a statistical confidence interval |

The ranges can be correlated. A difficult native integration can affect every downstream package. If the compatibility gate fails, spend the next work block identifying the failure and revise the schedule. Do not represent prerecorded playback as live simulation. A full custom photoreal renderer, physically calibrated flight model and broad scene library are outside the 60-hour release and could require hundreds of hours. Estimate them after selecting a hardware target and validation protocol.

## 35. First-release feature contract

The release succeeds when a reviewer can launch or follow the documented setup, run a visual policy in one courtyard, inspect what the policy received, replay a time-aligned run and compare a baseline with a controlled perturbation.

| ID | Required behavior | Acceptance evidence |
|---|---|---|
| P0-01 | Launch one supported PX4/Gazebo configuration with a pinned environment manifest | Clean setup instructions and captured successful launch |
| P0-02 | Render one coherent industrial courtyard with a landing mark, facade, service lane and obstacles | Sensor captures and observer screenshots reviewed at the supported camera distances |
| P0-03 | Display a live observer and the actual delivered policy camera stream | Show frame IDs, simulation timestamps and stale/disconnected states |
| P0-04 | Connect a documented visual baseline controller to the simulated vehicle | A recorded mission shows inputs, outputs, state and outcome |
| P0-05 | Record raw and delivered frame references, actions, poses, configuration and events | A run manifest resolves each artifact and explains timestamp domains |
| P0-06 | Scrub a recorded run with synchronized camera, trajectory and telemetry | Selecting a time updates all available views and exposes missing data |
| P0-07 | Apply one supported input-delay perturbation and compare matched runs | Report applied delay, seed, configuration and outcome for both runs |
| P0-08 | Export a compact reproducible evidence bundle | A second local replay reads the bundle without a running simulator |
| P0-09 | Document limitations and test core logic | Automated tests cover transforms, timestamp matching, metrics and corrupt bundles |
| P0-10 | Provide a public-safe prerecorded demo | Demo labels recorded data and includes setup and license notes |

The controller may be a transparent image-based baseline. Any ground-truth assistance must be disclosed and excluded from claims of camera-only autonomy. If the baseline cannot complete the mission, preserve the failed run and report the limitation.

## 36. Expansion backlog

These are optional follow-on packages. Estimates are incremental rough engineering hours after the P0 interfaces exist. They are not included in the 60-hour target. Select features by evidence of user value and integration cost.

| Priority | Feature | Useful outcome and acceptance | Extra effort |
|---|---|---|---:|
| P1 | Frame provenance inspector | Click a frame to reveal capture time, delivery time and applied transforms | 4–8 h |
| P1 | Sensor versus observer overlay | Toggle calibrated frustum and projection with a coordinate test | 4–8 h |
| P1 | Repeatable scenario presets | Versioned seeds recreate courtyard layouts and report scene hashes | 4–8 h |
| P1 | Batch experiment runner | Queue bounded paired trials with cancellation and per-run status | 6–12 h |
| P1 | Failure event bookmarks | Jump to timeout, collision or tracking-loss events in replay | 3–6 h |
| P1 | Camera calibration import | Load intrinsics and distortion coefficients with validation and provenance | 5–10 h |
| P1 | Flight envelope warnings | Flag configured limits and show the source of each threshold | 3–6 h |
| P1 | Compare synchronized runs | Align by simulation time or declared event and show alignment uncertainty | 5–10 h |
| P1 | Policy adapter interface | Swap a local policy implementation using a versioned input/output contract | 5–10 h |
| P1 | Experiment report export | Generate a self-contained report with plots, run IDs and limitations | 4–8 h |
| P1 | Material quality presets | Compare texture resolution and shadow settings with measured frame cost | 4–8 h |
| P1 | Sensor noise controls | Apply seeded blur or noise and record exact parameters | 4–8 h |
| P1 | Scene validation tool | Check scale, missing assets, collision bounds and camera clipping | 5–10 h |
| P2 | Second scene family | Test generalization in a distinct layout with separately reviewed assets | 12–24 h |
| P2 | Optical flow overlay | Show estimated flow with algorithm settings and invalid regions | 6–12 h |
| P2 | PX4 log import | Map supported fields with explicit units and missing-data handling | 8–16 h |
| P2 | Measured camera evaluation | Compare held-out calibration images and report residuals | 12–24 h |
| P2 | Learned policy adapter | Evaluate a user-supplied model with resource limits and deterministic settings where possible | 8–20 h |
| P2 | Photogrammetric scene | Reconstruct a permitted site and evaluate held-out views and scale | 20–50 h |
| P2 | Renderer comparison | Measure matched camera views, timing and closed-loop effects across supported backends | 15–35 h |
| P2 | Collaborative annotations | Store portable review notes linked to run timestamps | 6–14 h |

No feature earns completion merely by adding a control to the interface. Each needs data provenance, a working behavior, failure handling and a test. Evaluate novelty against comparable simulators and debugging tools before making uniqueness claims.

## 37. Visual reference boards and acceptance

The following generated reference boards establish art direction and interface hierarchy. They are aspirational concept images. Their text, numbers, plots and vehicle details are illustrative and have no experimental evidentiary value. The required behaviors in section 35 take precedence over controls visible in a concept image.

### 37.1 Live workstation

![Live simulator workstation concept](visual-references/01-live-workstation.png)

Use a restrained graphite workspace with a large central 3D viewport, a narrow scene hierarchy, a right-hand sensor and telemetry inspector, and a bottom timeline. Keep the viewport visually dominant. At a 1440 × 900 desktop viewport, target approximately 55–65% of usable width for the main view, 15–20% for navigation and 20–25% for the inspector. Adjust these proportions to accommodate readable content. The timeline spans the workspace below the main panels.

### 37.2 Coordinate calibration and tool navigation

The primary workstation presents one viewport and keeps the live camera primary when a local native source is connected. Preview values remain marked as preview. Scene selection, camera provenance, PX4 telemetry, replay, comparison, bookmarks and ULog inspection live on the Advanced tools page so they retain their existing modules without creating a second viewport in the main experience.

World ENU to PX4 local NED registration requires explicit world and estimator origin IDs, a right-handed rotation, translation in metres, evidence provenance, and validity timestamps. Camera intrinsics may be imported from explicit CameraInfo or derived from an SDF camera's resolution and horizontal FOV under stated square-pixel and centered-principal-point assumptions. An SDF sensor pose does not establish vehicle camera extrinsics or world registration. Projection residuals remain unavailable until measured point correspondences are supplied.

Primary references: [ROS CameraInfo](https://docs.ros.org/en/rolling/p/sensor_msgs/msg/CameraInfo.html) defines camera calibration and frame identity fields; [SDFormat sensor specification](https://sdformat.org/spec/1.12/sensor) defines camera image, FOV and pose configuration. The implemented SDF derivation uses the documented pinhole relation only for the scene's explicit camera configuration.

Use cyan for the selected state and primary trace, amber for warnings or comparison conditions, red for failures and neutral gray for inactive elements. Pair status colors with text or icons. Keep panel borders subtle and typography compact but legible. Use tabular numerals for telemetry, explicit units and a visible simulation clock.

Show actual camera data in the sensor pane. Label observer and policy views separately. Provide pause, resume, single-step and scrub controls where supported. Disabled controls explain why they are unavailable. At narrower widths, collapse the hierarchy and inspector into tabs while preserving the main view and transport controls. Support keyboard operation, visible focus, reduced motion and screen-reader names.

### 37.2 Courtyard appearance

![Industrial courtyard appearance concept](visual-references/02-courtyard-appearance.png)

Aim for a believable, maintained industrial service courtyard. Include a marked landing area, concrete joints, plausible drainage, utility doors, conduits and a small number of safety fixtures. Use consistent real-world scale and material response. Concrete should show subtle roughness and localized wear. Avoid uniformly scattered dirt, excessive gloss and repetitive textures.

At the reference observer angle, silhouettes and contact shadows should read clearly. For the policy camera, verify the same geometry, markings and lighting from the actual supported flight path. Sensor rendering may differ from the observer renderer. Record those differences and inspect actual delivered frames. The concept image sets a visual target and does not establish achievable real-time performance.

### 37.3 Analysis workstation

![Analysis comparison workstation concept](visual-references/03-analysis-workstation.png)

Provide synchronized baseline and perturbed views, an aligned trajectory plot, a comparison table and an evidence inspector. Display run IDs, condition names, time basis, units and sample availability. A selection in any view moves the shared cursor. If frames are unavailable, show an explicit missing-frame state. Avoid inventing intermediate images.

The illustrated blur is conceptual. An input-delay experiment should deliver older frames and record their age. Blur requires a separate declared perturbation. Compute metrics from recorded samples and show the metric definition and comparison window. Relative changes with a zero baseline should be marked undefined.

### 37.4 Review checklist

- Capture the live, paused, disconnected, replay and comparison states at desktop sizes.
- Inspect screenshots at 100% zoom for clipping, unreadable labels and confusing overlapping panels.
- Verify actual sensor images and observer images from at least three points along the mission.
- Record the hardware, scene hash, renderer settings and measured frame delivery rate.
- Check keyboard navigation and distinguish all statuses without relying on color alone.
- Review camera motion for shadow flicker, texture shimmer, clipping and implausible scale.
- Confirm that the interface remains useful when camera data, telemetry or a run artifact is missing.
- Compare the implemented appearance with these boards and document material deviations.

Reference prompts and generation notes are in the accompanying reference folder.
