# Native bundle browser replay

This browser path opens a completed native replay export from a local folder
picker. It does not upload bundle contents to the workstation server. The
browser checks `bundle.json`, verifies every listed artifact with SHA-256 one
artifact at a time, checks camera-index paths and byte sizes, and accepts
bounded `rgb8` frames with recorded width, height and row stride. Raw bytes are
not retained after verification; the browser keeps local `File` handles and
reads the selected frame when seeking. The visible import budget defaults to
1,024 MiB and can be set to 256, 1,024 or 2,048 MiB. Additional limits are
256 MiB per file, 8 MiB per metadata file, 32 MiB total metadata, and
16,777,216 pixels per image. Progress is shown during hash checks, and the
Cancel import button aborts validation. Unsupported encodings, invalid paths,
malformed JSON, missing files, budget overruns and hash mismatches are
reported. SHA-256 detects accidental corruption; it does not authenticate who
produced a bundle.

On the host with the private recording, export to a new directory outside the
repository:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 scripts/export_native_recording.py \
  /path/to/native-run-directory /path/to/new-replay-bundle
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 scripts/replay_bundle.py \
  /path/to/new-replay-bundle --max-bytes 67108864 --seek-ns 0
```

The replay CLI verifies the bundle before the browser import. Raise the export
and CLI limits on that host as needed, then choose a browser budget that covers
the exported bundle. The 1,024 MiB default accepts the local 777 MiB recording
used for verification. Keep private bundles outside the checkout.

Build the public allowlisted workstation, then start the loopback-only static
server:

```sh
npm run build
PYTHONDONTWRITEBYTECODE=1 python3 scripts/serve_replay.py --port 8766
```

Open `http://127.0.0.1:8766/web/`, choose **Import verified native replay folder**,
and select the exported bundle directory. Seeking or playing the timeline
selects the latest camera frame at or before the cursor; playback range is set
from first to last camera timestamp. The inspector shows its source clock,
timestamp, frame ID and verification status. The server binds only to IPv4
loopback and serves the generated public allowlist, including the workstation
and its pinned Three.js files. It does not make the bundle path addressable
over HTTP.

The route smoke check on 2027-01-01 returned HTTP 200 for `/web/` and the
Three.js module, then HTTP 404 for `/package.json`, confirming that the
repository root is not served.

Native telemetry is selected only when its recorded mapping status is
`identity` and its declared clock matches the camera simulation clock. If a
PX4 boot-time record has no verified mapping, the inspector says so and leaves
position and velocity unavailable. No clock offset is inferred. The timeline's
position plot and event bookmarks remain synthetic fixtures; the header identifies this
mixed state. Observer geometry and policy-camera panes do not follow the
recorded camera cursor, and the displayed observer camera is not policy input.

The folder picker and file reads follow the browser [File API](https://www.w3.org/TR/FileAPI/);
artifact digests use the [Web Cryptography API](https://www.w3.org/TR/WebCryptoAPI/).
The existing native export uses Python's documented
[hashlib](https://docs.python.org/3/library/hashlib.html) SHA-256 implementation.

Local verification on 2027-01-01 ran the production browser importer directly
against the private bundle on disk, without starting an HTTP server. It
verified 227 inventory artifacts, 267 camera frames and 214 telemetry samples
within the 1,024 MiB budget (777.4 MiB total). Focused fixtures cover budget
boundaries, cancellation, padded RGB8 decoding, index entries without explicit
stride, and telemetry timestamps in milliseconds against camera timestamps in
nanoseconds. This verifies the real recording's file shapes and hashes, but
does not establish interactive browser rendering or seeking. `npm run
test:replay-browser` was attempted, but Playwright could not launch because its
pinned Chromium executable is absent in this environment. Browser UI acceptance
therefore remains unverified.
