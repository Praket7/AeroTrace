import queue
import threading
import unittest

from aerotrace.bridge_queue import FrameFanout, Subscriber


class BridgeQueueTests(unittest.TestCase):
    def test_slow_consumer_does_not_hold_up_producer_or_fast_consumer(self):
        slow, fast = Subscriber(2), Subscriber(2)
        fanout = FrameFanout([slow, fast])
        finished = threading.Event()
        received = []

        def produce():
            for frame in range(100):
                fanout.publish(frame)
                received.append(fast.receive_nowait())
            finished.set()

        thread = threading.Thread(target=produce, daemon=True)
        thread.start()
        self.assertTrue(finished.wait(2), 'producer waited for stalled subscriber')
        thread.join()
        self.assertEqual(received, list(range(100)))
        self.assertEqual([slow.receive_nowait(), slow.receive_nowait()], [0, 1])
        with self.assertRaises(queue.Empty):
            slow.receive_nowait()
        self.assertEqual((slow.stats().offered, slow.stats().enqueued, slow.stats().dropped), (100, 2, 98))
        self.assertEqual(fast.stats().dropped, 0)
        self.assertEqual(fanout.publish(100), 0)
        self.assertEqual(slow.receive_nowait(), 100)

    def test_validation_and_drop_result(self):
        for capacity in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                Subscriber(capacity)
        subscriber = Subscriber(1)
        with self.assertRaises(ValueError):
            FrameFanout([subscriber, subscriber])
        with self.assertRaises(TypeError):
            FrameFanout([object()])
        fanout = FrameFanout([subscriber])
        self.assertEqual(fanout.publish('first'), 0)
        self.assertEqual(fanout.publish('dropped'), 1)
        self.assertEqual(subscriber.receive_nowait(), 'first')


if __name__ == '__main__':
    unittest.main()
