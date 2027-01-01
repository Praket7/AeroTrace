import unittest

from aerotrace.mission_outcome import MissionOutcome


def mission(**kwargs):
    return MissionOutcome(**({'start_ns': 100, 'tolerance_m': 0.5, 'dwell_ns': 10,
                              'timeout_ns': 50, 'max_gap_ns': 6} | kwargs))


class MissionOutcomeTests(unittest.TestCase):
    def test_tolerance_dwell_and_gap_boundaries(self):
        m = mission()
        self.assertEqual(m.update(100, 0.5).dwell_ns, 0)
        self.assertEqual(m.update(106, 0.5).dwell_ns, 6)
        result = m.update(110, 0.5)
        self.assertEqual((result.status, result.elapsed_ns, result.dwell_ns), ('success', 10, 10))
        with self.assertRaises(ValueError):
            m.update(111, 0)

    def test_outside_missing_and_gap_reset(self):
        for reset in ((106, 0.50001), (106, None), (107, 0.1)):
            with self.subTest(reset=reset):
                m = mission()
                m.update(100, 0.1)
                self.assertEqual(m.update(*reset).dwell_ns, 0)
                self.assertEqual(m.update(110, 0.1).status, 'running')

    def test_timeout_and_failure_precedence(self):
        m = mission(dwell_ns=50, max_gap_ns=50)
        m.update(100, 0)
        result = m.update(150, 0)
        self.assertEqual((result.status, result.reason, result.elapsed_ns), ('failure', 'timeout', 50))
        self.assertEqual(mission().fail(105, 'tracking_lost').reason, 'tracking_lost')
        self.assertEqual(mission().fail(151, 'tracking_lost').reason, 'timeout')
        self.assertEqual(mission().update(151, None).reason, 'timeout')

    def test_zero_dwell_and_validation(self):
        self.assertEqual(mission(dwell_ns=0).update(100, 0.5).status, 'success')
        for changes in ({'tolerance_m': float('nan')}, {'dwell_ns': -1}, {'timeout_ns': 0}, {'max_gap_ns': True}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                mission(**changes)
        m = mission()
        for t, e in ((99, 0), (100, -1), (100, float('inf')), (100, True)):
            with self.subTest(t=t, e=e), self.assertRaises(ValueError):
                m.update(t, e)
        m.update(100, 0)
        with self.assertRaises(ValueError):
            m.update(100, 0)
        with self.assertRaises(ValueError):
            m.fail(101, ' ')
        self.assertEqual(m.update(106, 0).dwell_ns, 6)


if __name__ == '__main__':
    unittest.main()
