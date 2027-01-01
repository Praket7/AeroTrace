import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from aerotrace.frame_identity import CapturedFrame
from aerotrace.frame_store import FrameStore, FrameStoreError
from aerotrace.gazebo_camera import parse_image


class FrameStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'frames.sqlite'
        fixture = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/gazebo-camera-synthetic.json').read_text())
        self.capture = CapturedFrame.assign(parse_image(fixture['message'], topic=fixture['topic'],
            arrival_utc=fixture['arrival_utc'], provenance=fixture['evidence_type']))
        self.delivery = self.capture.transformed('fixture transform').deliver()

    def write(self, store):
        store.record_capture(self.capture)
        store.record_delivery(self.delivery, b'\x01\x02', width_px=2, height_px=1, step_bytes=2,
                              encoding='mono8', delivery_utc='2027-01-01T00:00:01Z')

    def test_persistence_lookup_and_lineage(self):
        with FrameStore(self.path) as store:
            self.write(store)
        with FrameStore(self.path) as store:
            capture = store.get_capture(self.capture.capture_id)
            delivery = store.get_delivery(self.delivery.delivery_id)
            self.assertEqual(capture['image'], self.capture.frame.data)
            self.assertEqual(capture['metadata']['source_time_ns'], self.capture.frame.source_time_ns)
            self.assertEqual(capture['metadata']['source_clock'], self.capture.frame.source_clock)
            self.assertEqual(delivery['image'], b'\x01\x02')
            self.assertEqual(delivery['capture_id'], self.capture.capture_id)
            self.assertEqual(delivery['metadata']['operations'], ['fixture transform'])
            self.assertEqual(delivery['metadata']['delivery_utc'], '2027-01-01T00:00:01Z')
            with self.assertRaises(FrameStoreError): store.get_delivery('missing')
            with self.assertRaises(sqlite3.IntegrityError): store.record_capture(self.capture)

    def test_corruption_detected_for_both_images(self):
        with FrameStore(self.path) as store:
            self.write(store)
            store.db.execute('UPDATE deliveries SET image = ?', (b'xx',))
            with self.assertRaisesRegex(FrameStoreError, 'checksum'): store.get_delivery(self.delivery.delivery_id)
            store.db.execute('UPDATE captures SET image = ?', (b'bad',))
            with self.assertRaisesRegex(FrameStoreError, 'checksum'): store.get_capture(self.capture.capture_id)

    def test_missing_capture_and_invalid_delivery(self):
        with FrameStore(self.path) as store:
            with self.assertRaises(FrameStoreError):
                store.record_delivery(self.delivery, b'x', width_px=1, height_px=1, step_bytes=1,
                                      encoding='mono8', delivery_utc='2027-01-01T00:00:01Z')
            store.record_capture(self.capture)
            with self.assertRaises(FrameStoreError):
                store.record_delivery(self.delivery, b'x', width_px=1, height_px=2, step_bytes=1,
                                      encoding='mono8', delivery_utc='bad')
            with self.assertRaises(FrameStoreError): store.get_delivery(self.delivery.delivery_id)


if __name__ == '__main__':
    unittest.main()
