# Seeded courtyard observer presets

The observer opens the canonical default courtyard. In the expanded observer
panel, choose **Seeded courtyard preset**, enter an integer seed from 0 through
4294967295, and select **Load scene**. Seed 42 is included in the repository.
The browser checks the report identity, selected seed, generated browser-scene
SHA-256 and the cabinet offset recorded in provenance before replacing the
observer geometry. The status line shows the source manifest and preset identity
hashes. A missing preset or a mismatch leaves the current scene visible and
reports an error. This is integrity checking for generated artifacts; it does
not authenticate artifacts against a remote signer.

To reproduce seed 42 and its native SDF locally:

```sh
python3 -m scripts.scenario_preset \
  --layout courtyard-props-v1 \
  --seed 42 \
  --output-dir web/public/scenarios/courtyard-props-v1/42
```

The output contains `scene.sdf` for native scene use, `scene.json`, the exact
`browser-scene.json` used by the observer, and `preset-report.json`. To prepare
a different seed for a static browser build, run the same command with that
seed and a matching directory under
`web/public/scenarios/courtyard-props-v1/<seed>`, then build the public site.
The checked-in browser artifact is seed 42; arbitrary seeds are not generated
inside the browser. The default courtyard and existing run fixtures remain
available unchanged. Observer rendering remains a separate simplified view,
not policy camera input.

The report identity binds the generator/schema, layout, seed, source manifest
digest, discrete variation record and hashes for every generated artifact.
SHA-256 is used through Python `hashlib` and the browser Web Crypto API
([Python documentation](https://docs.python.org/3/library/hashlib.html),
[W3C Web Crypto API specification](https://www.w3.org/TR/WebCryptoAPI/#SubtleCrypto-method-digest).

`scripts/build_declared_presets.py --output PATH` creates a unique staging
directory beside `PATH`, verifies its generated files, then renames it into
place. It rejects traversal components and symlinks in the destination path.
An existing destination is replaced only when it is a directory carrying this
builder's ownership marker; arbitrary existing directories and files are left
untouched. Concurrent builds targeting the same path are rejected. If
generation or installation fails before the swap completes, the previous
owned output is retained or restored and staging is removed. Remove an owned
directory yourself before adopting a path that contains unrelated user data.
