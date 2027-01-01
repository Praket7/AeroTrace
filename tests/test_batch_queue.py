import threading
import unittest

from aerotrace.batch_queue import Cancelled, run_batch


class BatchQueueTests(unittest.TestCase):
    def test_pairs_status_and_partial_failure(self):
        updates = []
        def runner(pair, condition, cancel):
            if pair == 1 and condition == 'treatment':
                raise ValueError('fixture failure')
            return {'pair': pair, 'condition': condition}
        runs = run_batch(2, runner, threading.Event(),
                         lambda rows: updates.append([r['status'] for r in rows]))
        self.assertEqual([r['status'] for r in runs], ['completed', 'failed', 'completed', 'completed'])
        self.assertEqual(runs[1]['error']['message'], 'fixture failure')
        self.assertIn('running', updates[1])
        self.assertEqual([r['pair_id'] for r in runs], [1, 1, 2, 2])

    def test_cancellation_during_run_and_before_start(self):
        cancel = threading.Event()
        def runner(pair, condition, token):
            token.set()
            raise Cancelled()
        runs = run_batch(2, runner, cancel)
        self.assertEqual([r['status'] for r in runs], ['cancelled'] * 4)
        self.assertIn('started_at_utc', runs[0])
        self.assertNotIn('started_at_utc', runs[1])
        self.assertEqual([r['status'] for r in run_batch(1, runner, cancel)], ['cancelled'] * 2)

    def test_completed_result_retained_on_cancellation(self):
        cancel = threading.Event()
        def runner(pair, condition, token):
            token.set()
            return 'finished'
        runs = run_batch(1, runner, cancel)
        self.assertEqual([r['status'] for r in runs], ['completed', 'cancelled'])
        self.assertEqual(runs[0]['result'], 'finished')

    def test_bounds(self):
        for count in (0, 21, True, 1.5):
            with self.assertRaises(ValueError):
                run_batch(count, None, threading.Event())


if __name__ == '__main__':
    unittest.main()
