import tempfile
import unittest
from pathlib import Path

from scripts.review_visual_references import VIEWS, build_report


class VisualReferenceReviewTests(unittest.TestCase):
    def test_report_pairs_available_capture_and_marks_missing_views(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            captures = root / 'captures'
            captures.mkdir()
            (captures / 'facade.png').write_bytes(b'fixture')
            expected = root / 'expected.png'
            expected.write_bytes(b'fixture')
            report = build_report(captures, expected)
            self.assertIn('Actual facade capture', report)
            self.assertIn('Missing actual capture', report)
            self.assertIn('No visual approval is inferred', report)
            for view in VIEWS:
                self.assertIn(f'<h2>{view}</h2>', report)

    def test_missing_expected_is_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = build_report(tmp, Path(tmp) / 'absent.png')
            self.assertIn('Missing expected composition', report)
            self.assertIn('incomplete: capture or expected image missing', report)


if __name__ == '__main__':
    unittest.main()
