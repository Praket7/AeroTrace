import json
import unittest
from dataclasses import replace
from pathlib import Path

from aerotrace.delay_queue import DelayQueue
from aerotrace.frame_identity import CapturedFrame
from aerotrace.gazebo_camera import parse_image


class DelayQueueTest(unittest.TestCase):
    def setUp(self):
        fixture = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/gazebo-camera-synthetic.json').read_text())
        self.frame = parse_image(fixture['message'], topic=fixture['topic'],
                                 arrival_utc=fixture['arrival_utc'], provenance=fixture['evidence_type'])

    def capture(self, time):
        return CapturedFrame(f'capture-{time}', replace(self.frame, source_time_ns=time))

    def test_zero_delay_and_repeated_delivery(self):
        queue = DelayQueue(0, 2)
        capture = self.capture(10)
        queue.push(capture)
        self.assertIsNone(queue.deliver(9))
        first = queue.deliver(10)
        second = queue.deliver(10)
        self.assertEqual(first.frame.lineage.capture.capture_id, capture.capture_id)
        self.assertNotEqual(first.frame.delivery_id, second.frame.delivery_id)
        self.assertEqual(first.age_ns, 0)
        self.assertEqual(first.frame.lineage.operations, ('delay 0 ns',))

    def test_delay_startup_reordering_and_pause(self):
        queue = DelayQueue(5, 4)
        for time in (20, 10, 15):
            queue.push(self.capture(time))
        self.assertIsNone(queue.deliver(14))
        first = queue.deliver(20)
        self.assertEqual(first.frame.lineage.capture.capture_id, 'capture-15')
        self.assertEqual((first.delivery_time_ns, first.age_ns, first.delay_ns), (20, 5, 5))
        self.assertEqual(queue.deliver(20).frame.lineage.capture.capture_id, 'capture-15')
        self.assertFalse(queue.push(self.capture(12)))
        self.assertEqual(queue.deliver(25).frame.lineage.capture.capture_id, 'capture-20')
        with self.assertRaises(ValueError): queue.deliver(24)

    def test_capacity_duplicate_and_validation(self):
        queue = DelayQueue(10, 2)
        for time in (1, 2, 3): queue.push(self.capture(time))
        self.assertEqual((queue.buffered, queue.evicted), (2, 1))
        self.assertFalse(queue.push(self.capture(2)))
        self.assertIsNone(queue.deliver(11))
        self.assertEqual(queue.deliver(12).frame.lineage.capture.capture_id, 'capture-2')
        self.assertEqual(queue.rejected, 1)
        with self.assertRaises(ValueError): queue.push(CapturedFrame('other', replace(self.frame, topic='/other')))
        for delay, capacity in ((-1, 1), (0, 0), (True, 1), (0, True)):
            with self.assertRaises(ValueError): DelayQueue(delay, capacity)


if __name__ == '__main__':
    unittest.main()
