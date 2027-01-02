# Native bundle browser replay

This browser path opens a completed native replay export from a local folder
picker. It does not upload bundle contents to the workstation server. The
browser checks `bundle.json`, verifies every listed artifact with SHA-256,
checks camera-index paths and byte sizes, and accepts bounded `rgb8` frames
with recorded width, height and row stride. It reads only the selected frame
for display; total bundle size is capped at 64 MiB and an individual image at
16,777,216 pixels. Unsupported encodings, invalid paths, malformed JSON,
missing files and hash mismatches are reported as import errors. SHA-256 checks
detect accidental corruption; they do not authenticate who produced a bundle.

On the host with the private recording, export to a new directory outside the
repository:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 scripts/export_native_recording.py \
  /path/to/native-run-directory /path/to/new-replay-bundle
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 scripts/replay_bundle.py \
  /path/to/new-replay-bundle --max-bytes 67108864 --seek-ns 0
```

The replay CLI verifies the bundle before the browser import. If the bundle is
larger than the default 64 MiB, raise the export and CLI limits on that host,
then adjust the browser cap deliberately before opening it. The browser has a
fixed cap in this increment. Keep private bundles outside the checkout.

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

Evidence on 2027-01-01: `python3 scripts/validate_assets.py` reported zero
issues; `npm run build` passed; `node --check` passed for the replay,
workstation and playback modules and the end-to-end test; the replay decoder,
playback clock and timeline unit checks passed; and
`PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests:. python3 -m unittest -q
test_native_export` passed 4 tests. The Playwright end-to-end test now creates a
temporary synthetic bundle and checks timeline frame selection, RGB pixels and
unmapped telemetry text, but it could not launch here: Playwright's pinned
Chromium executable was absent, and the installed Google Chrome process
aborted with `SIGABRT` (cleanup reported `EPERM`). The browser download did not
complete in this environment. No private host recording was available, so
actual native host replay remains unverified.
