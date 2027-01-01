# Industrial workstation visual study

The default browser workstation uses a dark, reference-inspired layout with a scene tree, interactive external view, downward camera, telemetry, policy status and a scrub-able timeline. The detailed tools remain available under **Open detailed tools and evidence**. The navigation buttons open the corresponding tools.

## Scene and appearance

The courtyard is a real, orbitable Three.js scene in metres, with Z up. It includes a panelized utility building, access door and lamp, ventilation louvers, roof HVAC fans and guards, conduit, process pipes, flanges, a tank, chain-link fencing, an IBC tote, safety bollards, a trench drain, worn landing paint and a foreground service rail. The quadcopter has a body, arms, motors, propeller blades, lights, gimbal and landing skids.

The renderer uses daylight lighting, shadows, an environment map for reflections, PBR texture maps, a deterministic weathered paving map and contact stains. Drag to orbit, use the pan control to pan, reset the view with the move control, or enter fullscreen. The lighting and wind controls affect the preview. The timeline supports stepping, seeking and playback.

## Evidence boundary

This is an independently authored visual study based on the supplied image. It is not a pixel-exact reproduction or a photorealism qualification. The external view, downward view, timeline and telemetry use a synthetic hover trajectory. No AI policy is connected. The policy confidence curve is illustrative. The preview does not drive PX4 or Gazebo and its geometry is not synchronized with the project's existing SDF worlds. Use the detailed tools for the separate fixture and recording evidence workflows. Native scene parity and live sensor integration remain future work.

## Materials and reproduction

The included CC0 maps originate from [Poly Haven concrete floor](https://polyhaven.com/a/concrete_floor), [concrete](https://polyhaven.com/a/concrete) and [asphalt](https://polyhaven.com/a/asphalt_01). See the [license](https://polyhaven.com/en/license) and `scene/reference-materials/manifest.json` for source URLs, hashes and processing. Diffuse maps were converted to neutral grayscale and lightened. The original weathering map is derived from the included floor map and deterministic noise.

With Pillow and NumPy installed, regenerate the weathering map with `python3 scripts/generate-courtyard-weathering.py`. The checked-in map is used at runtime and no Python dependency is required to view it.

## Verification

Run `npm ci`, `npm run build`, and `node --test tests/web/*.test.mjs`. Run `npm run test:replay-browser` with Playwright Chromium installed or set `REPLAY_BROWSER_CHANNEL=chrome` for Chrome. Browser coverage checks preview controls and the existing detailed evidence tools. The visual study was inspected in Chrome at 1672 by 928 pixels. These checks do not establish physical accuracy or Gazebo/PX4 integration.
