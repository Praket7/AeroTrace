import unittest

from aerotrace.camera_metrics import camera_metrics


class CameraMetricsTest(unittest.TestCase):
    def test_age_repeat_and_drop_by_identity(self):
        result = camera_metrics([('a', 100, 2), ('b', 110, 0), ('c', 120, 0)],
                                [('d1', 'a', 130, 3), ('d2', 'a', 140, 1), ('d3', 'c', 150, 0)], clock='simulation')
        self.assertEqual((result['capture_count'], result['delivery_count'], result['repeated_delivery_count']), (3, 3, 1))
        self.assertEqual(result['dropped_capture_ids'], ['b'])
        self.assertEqual((result['deliveries'][0]['age_ns'], result['deliveries'][0]['age_lower_ns'], result['deliveries'][0]['age_upper_ns']), (30, 25, 35))
        self.assertEqual([r['repeated'] for r in result['deliveries']], [False, True, False])

    def test_missing_and_uncertain_clock(self):
        result = camera_metrics([('a', None, 0), ('b', 100, None), ('c', 100, 5), ('d', 100, 1)],
                                [('1', 'a', 120, 0), ('2', 'b', 120, 0), ('3', 'c', 98, 1), ('4', 'd', 90, 1), ('5', 'd', None, 1)], clock='mapped')
        rows = result['deliveries']
        self.assertEqual([r['status'] for r in rows], ['missing_timestamp', 'missing_uncertainty', 'uncertain_order', 'inconsistent_timing', 'missing_timestamp'])
        self.assertEqual((rows[2]['age_ns'], rows[2]['age_lower_ns'], rows[2]['age_upper_ns']), (-2, -8, 4))
        self.assertIsNone(rows[1]['age_ns'])
        self.assertEqual(result['repeated_delivery_count'], 1)

    def test_invalid_and_empty(self):
        self.assertEqual(camera_metrics([], [], clock='sim')['dropped_capture_count'], 0)
        cases = [([('a', 1, 0), ('a', 2, 0)], []), ([('a', 1, 0)], [('d', 'missing', 2, 0)]),
                 ([('a', 1, 0)], [('d', 'a', 2, 0), ('d', 'a', 3, 0)]),
                 ([('a', True, 0)], []), ([('a', 1, -1)], [])]
        for captures, deliveries in cases:
            with self.subTest(captures=captures, deliveries=deliveries), self.assertRaises(ValueError):
                camera_metrics(captures, deliveries, clock='sim')
        with self.assertRaises(ValueError):
            camera_metrics([], [], clock=' ')


if __name__ == '__main__':
    unittest.main()
