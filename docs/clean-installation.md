# Clean installation verification (AT-073)

## Current checkout reconciliation (AT-199, 2027-01-01)

The README's local synthetic-workstation commands were rerun from this
checkout. At 2027-01-01 22:49 UTC, `python3 scripts/diagnose_install.py`
passed with CPython 3.10.18, Node 24.19.0 and npm 11.17.0; optional ULog,
OpenCV and Pillow decoders were present, and Gazebo `gz` reported 8.16.0.
`python3 scripts/preflight.py --fixture fixtures/preflight-synthetic.json`
passed in fixture mode. `npm ci --ignore-scripts --no-audit --no-fund
--cache /tmp/aerotrace-at199-npm` installed the lockfile, and `npm run build`
completed with zero public asset provenance findings. This verifies a local
static synthetic build only.

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_setup_recipe`
passed both setup-recipe tests. The documented Python discovery command,
`python3 -m unittest discover -s tests -v`, was not rerun in this bounded
reconciliation; previous full-suite evidence is preserved below. The
supported macOS 15 PX4/Gazebo recipe was not run on this macOS 27.3.1 host.
No SITL launch, live camera/telemetry, browser rendering, synchronized recorded
replay, controlled perturbation, or physical flight was validated. The current
build result therefore leaves PRD section 35 acceptance gates open.

## Local diagnostics (AT-187)

From the repository root, run `python3 scripts/diagnose_install.py` before
installing dependencies. It reports the active Python version, pinned Node and
npm versions, optional `pyulog`, OpenCV and Pillow modules, and common native
tools (`git`, `make`, `cmake`, `ninja`, `clang`, and Gazebo `gz`). Missing or
wrong Python/Node/npm versions return a nonzero status. Decoders and native
tools are informational and do not block the synthetic browser workflow. The
command only reads local version/module availability and does not install
packages or change system settings. Version sources are the repository's
[`environment.json`](../environment.json) and npm [`package.json`](../package.json)
engine declarations; Python exposes the running version through
[`platform.python_version`](https://docs.python.org/3/library/platform.html#platform.python_version).

Focused diagnostic tests use mocked missing tools and decoders, so they verify
the report and exit behavior without changing the host. They do not constitute
a clean-machine setup or native simulator validation.

At 2027-01-01 08:14 UTC, a fresh `git archive` of commit `3bcc64e` was extracted into an empty temporary directory on Apple Silicon (arm64), macOS 27.3.1, with Python 3.10.18, Node v24.19.0 and npm 11.17.0 already installed. This is a clean repository and npm cache test on an existing host, not a clean operating system or the supported macOS 15 simulator profile.

From the source checkout, the copy was prepared with `tmpdir=$(mktemp -d /tmp/aerotrace-install.XXXXXX)` and `git archive HEAD | tar -x -C "$tmpdir"`; subsequent commands ran in `"$tmpdir"`:

- `npm ci --no-audit --no-fund` failed with `EPERM` opening a file in the default npm cache. npm reported a cache ownership problem; the sandbox also restricts writes outside the workspace and temporary directory, so the exact cause was not independently established.
- `npm ci --cache "$tmpdir/.npm-cache" --no-audit --no-fund` succeeded, installing one package into the fresh copy. This is the documented `npm ci` install with an isolated writable cache and audit/funding requests disabled. npm documents [clean installs](https://docs.npmjs.com/cli/v11/commands/npm-ci/) and the configurable [cache path](https://docs.npmjs.com/cli/v11/using-npm/config#cache).
- `python3 -m unittest discover -s tests -v` passed 168 tests. Some tests deliberately print failure messages for simulated negative cases; the unittest summary was `OK`.
- `node tests/browser/observer-scene.mjs` and `node tests/browser/panel-controls.cjs` passed.
- `python3 scripts/preflight.py --fixture fixtures/preflight-synthetic.json` passed; this is synthetic fixture evidence only.
- `python3 -m http.server 8000 --bind 127.0.0.1`, followed by `curl -sS -o /dev/null -w 'web HTTP %{http_code}\n' http://127.0.0.1:8000/web/` and the equivalent request to `/node_modules/three/build/three.module.js`, returned HTTP 200 for both. The bind option restricts this check to loopback. HTTP responses do not prove browser rendering or WebGL operation.

The documented PX4 setup was not run: this host is outside the Gazebo-documented macOS 15 target, and the setup script changes host-wide dependencies. No clean supported host was available. No SITL launch, live camera, telemetry, public replay, or browser rendering was verified here. The PX4 dependency versions remain incompletely locked; see [compatibility evidence](compatibility.md). Next, repeat the full PX4 setup on macOS 15 Apple Silicon, capture resolved dependencies and a successful launch, and verify the browser in a supported graphical environment. Those results are needed for the PRD release gates; this standalone synthetic setup does not satisfy them.
