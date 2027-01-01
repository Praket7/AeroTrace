import json
import unittest
from pathlib import Path

from aerotrace.frame_identity import CapturedFrame, DeliveredFrame, FrameLineage
from aerotrace.gazebo_camera import parse_image


class FrameIdentityTest(unittest.TestCase):
    def setUp(self):
        fixture = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/gazebo-camera-synthetic.json').read_text())
        self.frame = parse_image(fixture['message'], topic=fixture['topic'],
                                 arrival_utc=fixture['arrival_utc'], provenance=fixture['evidence_type'])

    def test_transforms_and_repeated_delivery_keep_capture(self):
        capture = CapturedFrame.assign(self.frame)
        first_stage = capture.transformed('blur sigma=1 px')
        lineage = first_stage.transformed('resize 2x1 px')
        first, second = lineage.deliver(), lineage.deliver()
        self.assertEqual(first.lineage.capture.capture_id, capture.capture_id)
        self.assertEqual(second.lineage.capture.frame, self.frame)
        self.assertNotEqual(first.delivery_id, second.delivery_id)
        self.assertEqual(first.lineage.operations, ('blur sigma=1 px', 'resize 2x1 px'))
        self.assertEqual(first_stage.operations, ('blur sigma=1 px',))
        self.assertNotEqual(capture.deliver().delivery_id, first.delivery_id)

    def test_equal_images_are_separate_captures(self):
        self.assertNotEqual(CapturedFrame.assign(self.frame).capture_id,
                            CapturedFrame.assign(self.frame).capture_id)

    def test_missing_ids_and_lineage_rejected(self):
        capture = CapturedFrame.assign(self.frame)
        for value in (None, '', '  '):
            with self.subTest(value=value):
                with self.assertRaises(ValueError): CapturedFrame(value, self.frame)
                with self.assertRaises(ValueError): DeliveredFrame(value, FrameLineage(capture, ()))
                with self.assertRaises(ValueError): capture.transformed(value)
        with self.assertRaises(ValueError): FrameLineage(None, ())
        with self.assertRaises(ValueError): DeliveredFrame('delivery', None)
        with self.assertRaises(ValueError): CapturedFrame('capture', None)


if __name__ == '__main__':
    unittest.main()
