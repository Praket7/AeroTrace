# AeroTrace

AeroTrace is a browser workstation for reviewing drone scene context, camera views and flight telemetry. Its public synthetic mission makes the courtyard and review interface easy to explore without a simulator installation.

## Open AeroTrace

[Open the live status view](https://aerotracelab.vercel.app/web/index.html) · [Run the synthetic flight demo](https://aerotracelab.vercel.app/web/index.html?mode=demo) · [Open advanced tools](https://aerotracelab.vercel.app/web/tools.html)

The demo runs a deterministic 36 second presentation through takeoff, traverse, hover, return and landing. The same generated trajectory drives the observer vehicle and displayed position and velocity. It is synthetic browser animation. No PX4 process, Gazebo simulation or flight policy runs in this demo. Preview values are not live telemetry. The live status view shows published snapshots only when a publisher is connected.

## Screenshots

![AeroTrace courtyard scene](docs/screenshots/courtyard.png)

| Synthetic demo run | Advanced tools |
| --- | --- |
| ![AeroTrace synthetic demo run](docs/screenshots/demo-run.png) | ![AeroTrace advanced tools](docs/screenshots/tools.png) |

## Run locally

Use Node 24.19.0 and npm 11.17.0 for the public static build. Run `npm ci` and `npm run build` to install dependencies and create it. Native PX4 setup targets Python 3.10.18, and Python 3.11 is also covered by fast unit CI. Native compatibility checks include the simulator stack, while fast unit CI exercises isolated code without claiming native simulator compatibility. The static build does not start a simulator.

```sh
npm ci
npm run build
python3 -m http.server 8000 --directory dist/public
```

Open `http://localhost:8000/web/index.html?mode=demo` to run the synthetic mission. Open `http://localhost:8000/web/index.html` for hosted live status.

## Live publisher

Live snapshots require a supported local PX4 and Gazebo setup, a native capture process, a deployed `/api/live` endpoint with private Blob storage, and the `AEROTRACE_LIVE_API_URL` and `AEROTRACE_INGEST_KEY` environment variables. Keep the ingest key private. Hosted snapshots expire after fifteen seconds.

See [hosted live setup](docs/hosted-live.md), [native capture](docs/native-capture.md) and [compatibility requirements](docs/compatibility.md). A published camera image does not prove that a policy received the image. Camera intrinsics do not establish world registration. No physical flight validation is claimed.

## Development checks

Run the mission unit checks with `node --test tests/web/demo-mission.test.mjs`. The public build runs asset provenance and privacy checks. Existing focused checks are documented in [fast unit checks](docs/fast-unit-check.md). Build evidence and known limitations are in [public build notes](docs/public-build.md).

## Assets and license

Repository code is licensed under the [MIT License](LICENSE). Public assets retain individual provenance and license records in [the public asset manifest](scene/manifests/public-assets.json). Courtyard material sources and processing are documented in [the material manifest](scene/reference-materials/manifest.json).
