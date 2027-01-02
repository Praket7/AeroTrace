# Hosted live simulator snapshots

The hosted site reads `/api/live` every two seconds. The route reports `LIVE` only while its last authenticated simulator publication has a server receipt time under 15 seconds old. It stores one fixed JSON object in the project's private Vercel Blob store. The public response includes only that JPEG, its source frame/time labels, PX4 local NED position and velocity, source clock, and server receipt time. It never returns a Blob URL or ingest credential. The publisher does not run automatically.

## Local setup on the publishing Mac

The existing recorder remains responsible for starting the local loopback endpoint. Use its required observed manifest and retain the existing SITL flags you need, including `--unpaced-sitl` when the PX4 clock requires it and `--camera-info-topic` when collecting CameraInfo. Run it with the same selected camera topic and dialect that were validated for that simulator host.

Store the ingest key in the user config directory with restrictive permissions. Enter it through the hidden prompt so it is not echoed or placed in shell history:

```sh
mkdir -p -m 700 "$HOME/.config/aerotrace"
umask 077
read -s "AEROTRACE_KEY?Paste the Vercel ingest key: "
printf '\n'
printf '%s' "$AEROTRACE_KEY" > "$HOME/.config/aerotrace/live-ingest-key"
unset AEROTRACE_KEY
chmod 600 "$HOME/.config/aerotrace/live-ingest-key"
```

Install the publisher image dependency with `python3 -m pip install -r requirements-live.txt`. Start the recorder in one terminal, using the existing run manifest and recorder setup documented in [native capture](native-capture.md). For example, provide `--manifest`, `--output-root`, `--camera-topic`, `--camera-info-topic`, and `--dialect`; add `--unpaced-sitl` only when appropriate to the recorded clock mode. Then launch the publisher explicitly in another terminal:

```sh
export AEROTRACE_INGEST_KEY="$(cat "$HOME/.config/aerotrace/live-ingest-key")"
export AEROTRACE_LIVE_API_URL='https://YOUR-PRODUCTION-HOST/api/live'
python3 scripts/publish_live.py
unset AEROTRACE_INGEST_KEY
```

The URL must be the production HTTPS endpoint. The key is supplied only through the process environment, never as a command-line option. The CLI polls `http://127.0.0.1:8765/api/native` by default; use `--native-url` only for a different explicit loopback endpoint. It publishes at 1 Hz by default (0.1–2 Hz allowed), uses bounded HTTP timeouts, refuses redirects, verifies fresh live camera and telemetry statuses, resizes the image to at most 960 × 960 and encodes JPEG under the request limit. Ctrl-C stops the loop. An absent or stale local source produces no upload; errors are reported without exposing credentials.

## Build and deploy

Run `npm ci`, then `npm run build:vercel`. This runs the repository's static build and asset rights gate, bundles the Node 24 API function with the lockfile-pinned `@vercel/blob` SDK, and writes the Vercel Build Output API tree to `dist/vercel-output`. After linking this checkout to the intended Vercel project with the Vercel CLI, deploy the reviewed output with:

```sh
mkdir -p .vercel
rm -rf .vercel/output
cp -R dist/vercel-output .vercel/output
vercel deploy --prebuilt --prod
```

Vercel documents this prebuilt deployment flow in [Deploying Projects from Vercel CLI](https://vercel.com/docs/cli/deploying-from-cli) and the output layout in [Build Output API](https://vercel.com/docs/build-output-api). The Vercel project must have its private Blob store linked and `BLOB_READ_WRITE_TOKEN` plus `AEROTRACE_INGEST_KEY` configured in the production environment. Do not deploy or print the credentials from this repository workflow.

The API uses private Blob `put()` with `allowOverwrite: true` and a fixed pathname. Each public GET calls private `get()` with `useCache: false` to read the latest overwrite. These options follow [Vercel Blob SDK reference](https://vercel.com/docs/vercel-blob/using-blob-sdk) and [private storage documentation](https://vercel.com/docs/vercel-blob/private-storage). Vercel documents private Blob support in the JavaScript SDK from version 2.3 onward.

## Evidence and limits

Automated endpoint and publisher tests exercise constructed/fake samples. They do not establish that the host has a running PX4/Gazebo process, that its configured camera topic yields frames, or that the production Vercel project has deployed this build. A published frame is an observer camera snapshot; this flow does not claim policy-input delivery. PX4 state stays labeled local NED in metres and metres per second. It does not claim world registration or physical-flight validation.
