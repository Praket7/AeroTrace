# Workstation navigation and calibration change

## Changes

- The main page now contains one viewport and one timeline. The existing detailed scene, camera, telemetry, replay, comparison, bookmark and ULog modules are available from `web/tools.html`.
- Live camera and PX4 data remain explicitly separate from synthetic preview and recorded replay. No live session was launched for this change.
- Added explicit world ENU to PX4 local NED registration validation with origin IDs, proper rotation checks, translation in metres, evidence SHA-256, validity interval and optional measured reprojection residual.
- Added SDF camera intrinsics extraction for a uniquely named camera. Horizontal FOV is converted using the pinhole model with square-pixel and centered-principal-point assumptions stated in output. The SDF pose is preserved as sensor-relative configuration and does not imply vehicle extrinsics or world registration.
- Existing `calibration_snapshot` remains a single observed body-FRD to local-NED transform and explicitly says it is not time invariant. It is not used as world registration.

## Verification

- `python -m unittest tests.test_frame_transform tests.test_native_preparation tests.test_native_observation tests.test_native_mission tests.test_calibration tests.test_measured_camera tests.test_gazebo_camera` — 46 tests passed.
- `node --test tests/web/native-workstation-mode.test.mjs tests/web/native-replay.test.mjs tests/web/native-position.test.mjs` — 13 tests passed.
- `npm run build` — passed; public asset provenance reported 0 issues.

## Limits and next steps

- No actual PX4/Gazebo live camera or telemetry session was run, so live integration remains unverified.
- The courtyard SDF camera has a pose, 640 × 480 image and horizontal FOV, but no declared optical frame ID, surveyed vehicle extrinsics, or correspondence data. Its intrinsics are derived configuration, not a measured calibration. No residual is reported without measured correspondences.
- World to PX4 registration remains uncalibrated until a valid evidence document is created from measured correspondences and its numerical residuals are reviewed.

## Native camera metadata and registration path

The native stream recorder accepts an optional `--camera-info-topic` for a `gz.msgs.CameraInfo` publisher. The receiver uses a bounded queue and zero-timeout polling alongside image capture. The browser displays intrinsics only while camera info is fresh and its configured image topic, optical frame ID, and width and height match the current image. A missing, stale, or mismatched message is shown as unavailable. This data reports intrinsics only; it does not establish camera extrinsics or projection accuracy.

An operator-reported external probe of `x500_mono_cam_0` returned a 1280 × 960 image, `K = [539.93633, 0, 640; 0, 539.93637, 480; 0, 0, 1]`, zero distortion coefficients, and frame `x500_mono_cam_0::camera_link::imager`. The numeric values are recorded here as supplied probe output. The raw message and a repeat probe are not present in this repository, so this is not a test fixture or a reproducible live validation result. The SDF validation values remain separate and are not replaced by these reported values.

For an explicitly measured world-to-PX4 registration, create a private JSON file containing exactly the accepted `world_registration` fields (`world_origin_id`, `px4_origin_id`, `rotation_ned_from_enu`, `translation_ned_m`, `provenance`, `valid_from_utc`, and optional `valid_until_utc` and `reprojection_residual_px`) and pass it to the recorder:

```sh
python3 scripts/record_native_streams.py \
  --manifest /path/to/validated-run-manifest.json \
  --output-root /path/to/private-runs \
  --camera-topic "$CAMERA_TOPIC" \
  --camera-info-topic "$CAMERA_INFO_TOPIC" \
  --dialect common --registration /path/to/private-registration.json
```

The recorder validates the transform and validity interval before starting. The position view applies the inverse registered transform to live PX4 NED samples and identifies both origins. Without a supplied, currently valid registration, it displays the unregistered local PX4 view. Do not derive the transform from host receipt-time pairs or hardcode the observed approximate ENU offset: those pairs did not share synchronized clocks and had variable vertical error.

## Verification record for this change

- `npm run build` passed; public asset provenance reported 0 issues.
- `node --check web/native-workstation.mjs` and `node --check web/studio.mjs` passed.
- `node --test tests/web/native-workstation-mode.test.mjs` passed (7 tests), including stale and mismatched camera-info metadata.
- Focused Python camera, preparation, and transform tests passed. `test_native_capture` tests requiring a localhost listener cannot bind in this sandbox (`EPERM`); its first run also found and fixed compatibility issues in optional frame/topic metadata.
- `tests/e2e/entrypoints.test.mjs` covers both pages at 390 × 844 and 1440 × 900, advanced-tools/back/settings/replay navigation, and browser errors. It could not execute here because the sandbox denies the test server bind (`EPERM`); run it in the normal workstation environment.
