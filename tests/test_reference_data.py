import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.reference_data import ReferenceDataError, cache_asset, load_manifest, verify


class Response:
    def __init__(self, chunks):
        self.chunks = iter(chunks)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, _size):
        return next(self.chunks, b"")


class BrokenResponse(Response):
    def read(self, _size):
        chunk = next(self.chunks, b"")
        if chunk == b"raise-now":
            raise OSError("simulated connection reset")
        return chunk


class ReferenceDataTests(unittest.TestCase):
    def item(self, payload=b"pinned fixture bytes"):
        return {"id": "fixture", "filename": "fixture.bin", "url": "https://example.invalid/fixture",
                "sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload),
                "attribution": "test fixture", "rights_status": "test-only", "rights_note": "synthetic"}

    def test_repository_manifest_has_explicit_provenance_and_rights(self):
        manifest = load_manifest(Path(__file__).resolve().parents[1] / "reference-data/manifest.json")
        asset = manifest["assets"][0]
        self.assertEqual(asset["bytes"], 4053364)
        self.assertEqual(asset["rights_status"], "unverified")
        self.assertIn("07efc5ba91eea280fa48b6f8a061c9512c7b5c2b", asset["url"])

    def test_download_is_verified_before_becoming_visible(self):
        payload = b"pinned fixture bytes"
        with tempfile.TemporaryDirectory() as directory:
            result = cache_asset(self.item(payload), directory, lambda *_args, **_kwargs: Response([payload[:5], payload[5:]]))
            self.assertEqual(result.read_bytes(), payload)
            verify(result, self.item(payload))

    def test_hash_mismatch_leaves_no_destination_or_partial_file(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ReferenceDataError, "SHA-256 mismatch"):
                cache_asset(self.item(), directory, lambda *_args, **_kwargs: Response([b"X" * len(b"pinned fixture bytes")]))
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_interrupted_download_leaves_no_destination_or_partial_file(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ReferenceDataError, "size mismatch"):
                cache_asset(self.item(), directory, lambda *_args, **_kwargs: Response([b"short"]))
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_stream_exception_leaves_no_destination_or_partial_file(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(OSError, "connection reset"):
                cache_asset(self.item(), directory, lambda *_args, **_kwargs: BrokenResponse([b"partial", b"raise-now"]))
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_existing_corrupt_cache_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "fixture.bin").write_bytes(b"corrupt")
            with self.assertRaises(ReferenceDataError):
                cache_asset(self.item(), directory)


if __name__ == "__main__":
    unittest.main()
