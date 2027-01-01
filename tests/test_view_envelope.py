import json
import math
from pathlib import Path
import unittest

from aerotrace.view_envelope import classify_view


class ViewEnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.envelope = json.loads(Path('fixtures/view-envelope-synthetic.json').read_text())

    def check(self, position, direction):
        return classify_view(self.envelope, frame='synthetic_local_xyz', position_m=position, forward=direction)

    def test_inclusive_position_and_direction_boundaries(self):
        for position in ([-2, -1, 0], [2, 1, 3], [0, 0, 1]):
            self.assertEqual(self.check(position, [0, 1, 0])['status'], 'inside_declared_envelope')
        self.assertFalse(self.check([2.000001, 0, 1], [1, 0, 0])['position_inside'])
        self.assertFalse(self.check([0, 0, 1], [-0.000001, 1, 0])['direction_inside'])
        self.assertTrue(self.check([0, 0, 1], [0.000001, 1, 0])['direction_inside'])

    def test_position_and_direction_must_both_match(self):
        result = self.check([3, 0, 0], [-1, 0, 0])
        self.assertEqual(result, {'status': 'outside_declared_envelope', 'position_inside': False, 'direction_inside': False})

    def test_invalid_inputs_fail_closed(self):
        for position, direction in (([math.nan, 0, 0], [1, 0, 0]), ([0, 0, 0], [0, 0, 0]), ([0, 0, 0], [math.inf, 0, 0])):
            with self.assertRaises(ValueError):
                self.check(position, direction)
        with self.assertRaises(ValueError):
            classify_view(self.envelope, frame='other', position_m=[0, 0, 0], forward=[1, 0, 0])
        for field, value in [('min_position_m', [3, 0, 0]), ('max_angle_deg', -1), ('version', 2), ('version', True), ('forward_axis', [0, 0, 0])]:
            envelope = dict(self.envelope, **{field: value})
            with self.assertRaises(ValueError):
                classify_view(envelope, frame='synthetic_local_xyz', position_m=[0, 0, 0], forward=[1, 0, 0])


if __name__ == '__main__':
    unittest.main()
