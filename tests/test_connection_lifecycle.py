import unittest

from aerotrace.connection_lifecycle import ConnectionLifecycle


class ConnectionLifecycleTests(unittest.TestCase):
    def test_disconnect_reconnect_and_freshness(self):
        tracker = ConnectionLifecycle(10, now_ns=0, now_utc='2027-01-01T00:00:00Z')
        def event(method, ns, second):
            return getattr(tracker, method)(now_ns=ns, now_utc=f'2027-01-01T00:00:{second:02}Z')
        self.assertEqual(event('status', 0, 0).state, 'disconnected')
        self.assertEqual(event('connect', 1, 1).state, 'connecting')
        live = event('sample', 2, 2)
        self.assertEqual((live.state, live.last_sample_utc, live.sample_age_ns), ('live', live.observed_utc, 0))
        self.assertEqual(event('status', 11, 3).state, 'live')
        stale = event('status', 12, 4)
        self.assertEqual((stale.state, stale.state_since_utc, stale.sample_age_ns), ('stale', stale.observed_utc, 10))
        self.assertEqual(event('sample', 13, 5).state, 'live')
        disconnected = event('disconnect', 14, 6)
        self.assertEqual((disconnected.state, disconnected.sample_age_ns), ('disconnected', 1))
        connecting = event('connect', 15, 7)
        self.assertEqual((connecting.state, connecting.last_sample_utc, connecting.sample_age_ns), ('connecting', None, None))
        self.assertEqual(event('status', 100, 8).state, 'connecting')
        self.assertEqual(event('sample', 101, 9).state, 'live')

    def test_invalid_events_do_not_mutate(self):
        tracker = ConnectionLifecycle(1, now_ns=10, now_utc='2027-01-01T00:00:00Z')
        with self.assertRaises(ValueError):
            tracker.sample(now_ns=11, now_utc='2027-01-01T00:00:01Z')
        with self.assertRaises(ValueError):
            tracker.connect(now_ns=9, now_utc='2027-01-01T00:00:01Z')
        with self.assertRaises(ValueError):
            tracker.connect(now_ns=11, now_utc='bad')
        self.assertEqual(tracker.status(now_ns=10, now_utc='2027-01-01T00:00:00Z').state, 'disconnected')
        tracker.connect(now_ns=11, now_utc='2027-01-01T00:00:01Z')
        with self.assertRaises(ValueError):
            tracker.connect(now_ns=12, now_utc='2027-01-01T00:00:02Z')
        self.assertEqual(tracker.status(now_ns=11, now_utc='2027-01-01T00:00:01Z').state, 'connecting')

    def test_invalid_threshold(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                ConnectionLifecycle(value, now_ns=0, now_utc='2027-01-01T00:00:00Z')
