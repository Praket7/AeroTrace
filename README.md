# AeroTrace Lab

AeroTrace is a browser workstation for inspecting drone camera views, telemetry, scene context, and flight policy evidence. The public site opens in a hosted live view and remains useful when its simulator publisher is offline.

## Open AeroTrace

Open the [live workstation](https://aerotracelab.vercel.app/web/index.html). Try the [high detail synthetic preview](https://aerotracelab.vercel.app/web/index.html?live=preview) or the [guided comparison demo](https://aerotracelab.vercel.app/web/demo.html).

The preview uses authored courtyard geometry and hand made fixture values. It does not run PX4, Gazebo, or a flight policy. The live view shows only fresh snapshots submitted by an explicitly configured publisher. Offline status is expected when no publisher is connected.

## Run locally

Use Node 24.19.0 and npm 11.17.0 with the dependencies in `requirements-test.txt`. The native compatibility profile uses Python 3.10.18 and fast unit CI uses Python 3.11, while `npm ci` and `npm run build` prepare the static public build.

```sh
npm ci
python3 -m pip install -r requirements-test.txt
npm run build
python3 -m http.server 8000 --directory dist/public
```

Open `http://localhost:8000/web/index.html?live=preview` for the synthetic preview or `http://localhost:8000/web/index.html` for hosted live status. The public build is static and does not start a simulator.

## Connect a live publisher

Live data requires a supported local PX4 and Gazebo setup, an active native capture process, a deployed `/api/live` endpoint with private Blob storage, and the `AEROTRACE_LIVE_API_URL` and `AEROTRACE_INGEST_KEY` environment variables. Keep the ingest key private. The publisher accepts only loopback native input and HTTPS hosted output.

See [hosted live setup](docs/hosted-live.md), [native capture](docs/native-capture.md), and [compatibility requirements](docs/compatibility.md). Hosted snapshots expire after fifteen seconds. Camera intrinsics appear only when fresh Gazebo `camera_info` matches the image topic, frame, and dimensions. Intrinsics are scaled to the published image size. They do not establish world registration or validate camera extrinsics.

## Evidence and limits

Synthetic examples and replay fixtures are labeled as synthetic. Native component tests do not establish a working local simulator. A hosted image is a published simulator snapshot, not proof that a policy received that image. Camera intrinsics are reported only with matching fresh source metadata. World to PX4 registration remains unavailable unless separately validated. No physical flight validation is claimed.

Run the focused checks with `python3 -m unittest tests.test_publish_live` and `node --test tests/live-api.test.mjs tests/web/hosted-live.test.mjs tests/web/demo.test.mjs`. The full fast unit sequence is documented in [fast unit checks](docs/fast-unit-check.md). See [public build evidence and limitations](docs/public-build.md) for asset provenance and deployment details.

## License

Repository code is licensed under the [MIT License](LICENSE). Public assets retain their individual provenance and license records in [the asset manifest](scene/manifests/public-assets.json). Courtyard texture sources and processing are documented in [the material manifest](scene/reference-materials/manifest.json).
