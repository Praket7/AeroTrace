import unittest

from aerotrace.sensor_timing import measure


class SensorTimingTests(unittest.TestCase):
    def test_intervals_and_delivery_coverage(self):
        report = measure([('a', 100, 2), ('b', 150, 3), ('c', 200, 1)],
                         [('x', 'a', 120, 1), ('y', 'a', 170, 1)], clock='sim')
        self.assertEqual(report['capture_intervals'][0]['interval_ns'], 50)
        self.assertEqual(report['capture_intervals'][0]['lower_ns'], 45)
        self.assertEqual(report['deliveries'][0]['age_ns'], 20)
        self.assertEqual(report['repeated_delivery_count'], 1)
        self.assertEqual(report['dropped_capture_ids'], ['b', 'c'])

    def test_disordered_and_missing_times(self):
        report = measure([('a', 10, 0), ('b', 10, 0), ('c', 9, 2), ('d', None, 0)], [], clock='sim')
        self.assertEqual([x['status'] for x in report['capture_intervals']],
                         ['non_increasing', 'uncertain_order', 'missing_timestamp'])
        self.assertIsNone(report['capture_intervals'][-1]['interval_ns'])

    def test_rejects_duplicate_identity(self):
        with self.assertRaises(ValueError):
            measure([('a', 1, 0), ('a', 2, 0)], [], clock='sim')
