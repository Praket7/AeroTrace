# Experiment evidence report

`python3 scripts/experiment_report.py tests/fixtures/synthetic_run /tmp/aerotrace-report.html` exports a standalone UTF-8 HTML report. The output must not already exist. It reads the bundle through the [verified directory importer](bundle-integrity.md), then parses the verified telemetry snapshot. It includes the run ID, complete declared manifest/configuration, provenance, event records, and each eligible position sample's horizontal distance from the world ENU origin. Sampling times and clock domains are shown per sample; samples with other frames, units or dimensions are counted as skipped. This metric is not tracking error or mission success. The importer uses SHA-256 as specified by [FIPS 180-4](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.180-4.pdf); hashes provide integrity relative to the inventory, not authentication.

The bundled example is hand-authored synthetic data, not a recorded or simulated flight or policy execution. It supplies one run, so the report cannot establish baseline/treatment differences, repeatability, flight outcomes, collision clearance, dropped-frame counts, or physical fidelity. The report does not infer missing values. It does not render plots or collect raw image bytes; its metric table and embedded manifest are self-contained for the declared scope. It is not a general comparison report and does not close P0-07 or P0-08. Next connect paired recorded runs, explicit metric definitions, failures and missing telemetry, and plots to a report with independently verified cross-references.

## Paired measurement plots (AT-177, partial)

The exporter accepts an optional `--paired-json FILE` input with schema version 2, an explicit `comparison_mode` (`frozen_input_replay` or `closed_loop_intervention`), and a nonempty `pairs` list. Each pair has a unique `pair_id`; each `baseline` and `treatment` arm declares a run ID, evidence URL or local `#fragment`, `trajectory_error_m`, `policy_latency_ms`, and `outcome` (`success`, `failure`, or `null`). The self-contained HTML draws SVG plots and makes each available point link to its arm's declared evidence. Null values are omitted and never interpolated or converted into outcomes.

Frozen-input replay represents evaluations against supplied/replayed policy inputs. It rejects non-null mission outcomes and labels its plotted values as descriptive output/measurement differences; it cannot establish mission intervention effects. Closed-loop intervention is a distinct declared mode that may include outcomes, but the mode label alone does not prove an intervention occurred or that arms were matched. The report says supplied pairings and measurements do not establish causation. Neither mode's measurements are loaded from or independently verified against the evidence links.

This input path validates field shape, mode, finite nonnegative numeric metrics, outcome labels, and safe evidence URL forms. It does not ingest those metrics from bundles, validate evidence contents, calculate trajectory error/latency, verify that runs are actually matched, or authenticate evidence. The plot's run ID/evidence association is therefore caller-supplied. Frozen-input mode rejects mission outcomes. The standalone fixture checks mode-specific language, this rejection, point links, explicit missing values, and rejection without output for unsafe links. It is constructed test data, not recorded or simulated evidence, and does not satisfy P0-07.

Evidence recorded 2027-01-01: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_experiment_report` passed 6 tests, including closed-loop labeling, frozen-input outcome rejection, deterministic single-run export and corrupt-bundle rejection. Test inputs are synthetic/hand-authored. Next connect typed metrics and their provenance to verified paired bundles and establish run/metric references before claiming experiment results.

Evidence recorded 2027-01-01 07:52 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_experiment_report.py' -v` passed 2 tests, including byte-identical regeneration and rejection of a changed artifact without writing a report. The corresponding `test_synthetic_bundle_fixture.py` command passed 1 test and `test_bundle.py` passed 6 tests. These checks use synthetic fixtures.

## Portable report and annotations (AT-099)

A version 1 UTF-8 JSON interchange document carries the complete generated HTML report and an array of review annotations. For example, create `notes.json` containing:

```json
[{"run_id":"synthetic-fixture-001","author":"Reviewer","text":"Inspect this sample.","time":{"value":123,"unit":"ms","clock":"synthetic_sim"}}]
```

Run `python3 scripts/experiment_export.py export tests/fixtures/synthetic_run notes.json /tmp/experiment.json`, then `python3 scripts/experiment_export.py reimport /tmp/experiment.json /tmp/experiment-copy.json`. Outputs must not already exist. Re-import validates and serializes the entire document, preserving report and notes; it does not add notes to the HTML or connect them to replay. The input bundle is verified once and the report and run ID come from that same snapshot. Notes are supplied by the author and must match that run ID; their time uses a nonnegative integer, explicit `ns`, `us`, `ms` or `s` unit, and a named source clock. No clock alignment or timestamp existence is inferred. The format is `aerotrace-experiment-export`, with integer `version: 1`; unknown versions and unknown or missing fields are rejected rather than silently dropped. Future versions require explicit support or migration. Values are limited to 2^53−1 for cross-language integer interoperability, and duplicate object keys are rejected, following the interoperability considerations of [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259). JSON is data: consumers must escape annotation text when displaying it and treat imported HTML as untrusted content. The format provides neither authentication nor independent evidence that annotations or report claims are true. It contains no raw bundle artifacts, so it cannot replace a replay bundle or verify its original inventory on re-import. This example is synthetic, not flight evidence.

Evidence recorded 2027-01-01 12:14 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_experiment*' -v` passed 7 tests. These cover a synthetic bundle export and byte-identical re-import, Unicode and markup-like note text, unsupported versions, malformed notes, and existing report and manifest behavior. Next integrate notes with replay and define a migration when another schema version exists; recorded-run interoperability has not been evaluated.

### Adding a review note (AT-088)

An existing export can be extended without manually editing JSON:

```sh
python3 scripts/experiment_export.py annotate /tmp/experiment.json /tmp/experiment-noted.json \
  --author 'Reviewer' --text 'Inspect this sample.' --time 123 --unit ms --clock synthetic_sim
```

The new file must not exist. The command validates the input and appends the author-supplied note using the export's run ID; it leaves the input untouched. Repeat with the new file as input to add more notes. The time and clock are supplied by the reviewer and are not checked against run samples. The interchange remains JSON data, so text containing markup must be escaped by any HTML consumer; the command does not render notes in the report or replay. JSON string escaping and integer interoperability follow [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259).

Evidence recorded 2027-01-01 12:49 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_experiment*' -v` passed 8 tests. The added CLI test appends two notes, re-imports them, checks Unicode, quotes, backslashes, newlines and markup-like text, and rejects a negative timestamp without creating output. It uses a synthetic document; replay integration and recorded-run interoperability remain future work.

### Paired review bundle (AT-180)

Export a paired report and its exact input together with a review manifest:

```sh
python3 scripts/experiment_review_bundle.py export paired.json /tmp/paired-review
python3 scripts/experiment_review_bundle.py verify /tmp/paired-review
```

The version 1 `review-manifest.json` lists SHA-256 digests for `paired-input.json` and `report.html`, the comparison mode, and every declared evidence URL or local fragment. Verification independently reads the bundle, checks both digests, regenerates the report from the included input, and checks that the links and mode agree with the manifest. The format uses Python's documented [`hashlib.sha256`](https://docs.python.org/3/library/hashlib.html). A checksum only detects changes relative to this manifest: the bundle does not authenticate its author, establish that a source URL is trustworthy, prove that linked evidence exists or matches the supplied measurements, or verify matching/intervention/causality. It also cannot establish omitted evidence, validate metrics against recordings, or elevate synthetic input into a recorded experiment. Local fragments point to anchors in the report; external HTTPS links are references and are not fetched. Extra unlisted files are ignored.

Evidence recorded 2027-01-01: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_experiment_review_bundle.py' -v` passed 2 tests. The tests use hand-authored paired input; one verifies in a separate Python process and one confirms tampering is rejected. No recorded experiment was available.
