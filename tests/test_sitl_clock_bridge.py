import unittest

from aerotrace.sitl_clock_bridge import SitlClockBridge, SitlClockPair


class SitlClockBridgeTests(unittest.TestCase):
    def test_explicit_pairs_feed_affine_mapping_without_arrival_fields(self):
        bridge = SitlClockBridge('px4_boot_ns', 'gazebo_sim_ns')
        for index in range(4):
            bridge.capture(SitlClockPair(
                f'event-{index}', 'px4_boot_ns', index * 1_000_000_000,
                8_000_000_000 + index * 1_001_000_000, 2_000_000,
                'same-event hardware timestamp pair'))

        estimate = bridge.estimate(residual_threshold_ns=10_000_000)
        self.assertEqual(estimate.status, 'estimated')
        self.assertEqual(estimate.source_clock, 'px4_boot_ns')
        self.assertEqual(estimate.target_clock, 'gazebo_sim_ns')
        self.assertAlmostEqual(estimate.slope, 1.001)
        self.assertGreaterEqual(estimate.uncertainty_ns, 2_000_000)
        self.assertEqual(len(bridge.pairs), 4)

    def test_backward_clock_pair_keeps_segments_separate_and_disables_estimate(self):
        bridge = SitlClockBridge('px4_boot_us', 'gazebo_sim_ns')
        for event, source, sim in (('a', 10, 100), ('b', 20, 110),
                                   ('c', 1, 120), ('d', 11, 130)):
            bridge.capture(SitlClockPair(event, 'px4_boot_us', source, sim, 1, 'paired'))
        self.assertEqual(len(bridge.segments().segments), 2)
        self.assertIsNone(bridge.estimate(residual_threshold_ns=5))

    def test_rejects_unpaired_or_invalid_source_observations(self):
        bridge = SitlClockBridge()
        with self.assertRaises(TypeError):
            bridge.capture({'source_time_ns': 4, 'sim_time_ns': 5})
        with self.assertRaisesRegex(ValueError, 'source clock'):
            bridge.capture(SitlClockPair('x', 'px4_boot_us', 4, 5, 0, 'paired'))
        with self.assertRaisesRegex(ValueError, 'uncertainty'):
            bridge.capture(SitlClockPair('x', 'px4_boot_ns', 4, 5, -1, 'paired'))
        self.assertEqual(bridge.pairs, ())


if __name__ == '__main__':
    unittest.main()
