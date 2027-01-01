import unittest

from aerotrace.reorder import ReorderBuffer


class ReorderTests(unittest.TestCase):
    def test_order_at_capacity_and_flush(self):
        buffer = ReorderBuffer(2)
        output = []
        for stamp in (30, 10, 20, 40, 35):
            output += buffer.push(stamp, {'stamp': stamp})
            self.assertLessEqual(buffer.buffered, 2)
        output += buffer.flush()
        self.assertEqual([item['stamp'] for item in output], [10, 20, 30, 35, 40])
        self.assertEqual(buffer.flush(), [])

    def test_duplicates_and_late_are_counted_without_displacement(self):
        buffer = ReorderBuffer(1)
        self.assertEqual(buffer.push(10, 'first'), [])
        self.assertEqual(buffer.push(10, 'conflict'), [])
        self.assertEqual(buffer.push(20, 'second'), ['first'])
        self.assertEqual(buffer.push(10, 'again'), [])
        self.assertEqual(buffer.push(5, 'late'), [])
        self.assertEqual(buffer.push(20, 'again'), [])
        self.assertEqual(buffer.flush(), ['second'])
        self.assertEqual((buffer.duplicates, buffer.late), (3, 1))
        self.assertEqual(buffer.push(10, 'old duplicate'), [])
        self.assertEqual(buffer.late, 2)

    def test_zero_capacity_and_flush_frontier(self):
        buffer = ReorderBuffer(0)
        self.assertEqual(buffer.push(2, 'two'), ['two'])
        self.assertEqual(buffer.push(1, 'one'), [])
        self.assertEqual(buffer.push(2, 'two again'), [])
        self.assertEqual((buffer.late, buffer.duplicates), (1, 1))
        buffer = ReorderBuffer(2)
        buffer.push(3, 'three')
        self.assertEqual(buffer.flush(), ['three'])
        self.assertEqual(buffer.push(2, 'too late'), [])
        self.assertEqual(buffer.late, 1)

    def test_invalid_inputs_do_not_change_state(self):
        for value in (-1, True, 1.5):
            with self.subTest(capacity=value), self.assertRaises(ValueError):
                ReorderBuffer(value)
        buffer = ReorderBuffer(1)
        for value in (-1, True, 1.5, None):
            with self.subTest(timestamp=value), self.assertRaises(ValueError):
                buffer.push(value, object())
        self.assertEqual((buffer.buffered, buffer.duplicates, buffer.late), (0, 0, 0))


if __name__ == '__main__':
    unittest.main()
