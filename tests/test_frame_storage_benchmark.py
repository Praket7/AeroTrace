import unittest

from scripts.benchmark_frame_storage import run


class FrameStorageBenchmarkTests(unittest.TestCase):
    def test_small_synthetic_workload_reports_bounded_queue_and_drops(self):
        result = run(8, 4, 3, 2)
        self.assertEqual(result['workload']['bytes_per_frame'], 96)
        self.assertEqual(result['workload']['queue_capacity_frames'], 2)
        self.assertEqual(result['result']['frames_written'] + result['result']['frames_dropped'], 3)
        self.assertGreater(result['result']['elapsed_seconds_including_drain_and_close'], 0)
        self.assertIn('logical_cpus', result['hardware'])


if __name__ == '__main__':
    unittest.main()
