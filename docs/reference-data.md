# Pinned reference data

`reference-data/manifest.json` is the checked-in registry for downloaded inputs. Each entry pins its source URL, expected byte count and SHA-256, attribution, and rights status. The pyulog sample is pinned to an upstream commit. Its data-specific redistribution rights remain **unverified**, so its bytes belong in the sibling operations cache, outside this repository.

Run the cache command from the repository root:

```sh
python3 scripts/reference_data.py px4-pyulog-sample
```

The default cache path is `../../reference-data`; set `AEROTRACE_REFERENCE_CACHE` or pass `--cache-dir` to use another location. The command verifies an existing cache before reuse. For a download, it streams into a temporary file in the cache directory, checks the declared size and SHA-256, then atomically renames the verified file into place. Errors and interrupted streams remove the temporary file. Python's [`hashlib`](https://docs.python.org/3/library/hashlib.html) supplies the SHA-256 implementation; [`os.replace`](https://docs.python.org/3/library/os.html#os.replace) is used for the final replacement.

Rights status is a provenance statement, not a license grant. `unverified` means the asset is useful for local parser regression but must not be redistributed or included in a release bundle until data-specific permission is established. Upstream repository code licensing alone does not resolve this sample's rights.

Evidence, 2027-01-01: focused tests exercise registry validation, verified cache creation, mismatch rejection, short and raised-stream cleanup, and corrupt cache rejection. `python3 scripts/reference_data.py px4-pyulog-sample` verified the supplied external sample's size and SHA-256. The focused unittest command passed the cache tests; all five importer tests skipped because `pyulog` is unavailable in this environment, so no sample import is claimed. This does not establish redistribution permission or constitute flight validation. Run `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_reference_data tests.test_ulog_import` from the repository root; the importer tests require `pyulog`.
