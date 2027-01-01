import unittest

from scripts.perturbation_sweep import blur, run


class PerturbationSweepTest(unittest.TestCase):
    def test_separate_reproducible_trials(self):
        result = run()
        self.assertEqual(result, run())
        trials = result['trials']
        self.assertEqual([t['config']['delay_ns'] for t in trials[:3]], [0, 10, 20])
        self.assertEqual([t['config']['sigma_px'] for t in trials[3:]], [0, 0.5, 1])
        baseline = trials[0]['deliveries']
        self.assertEqual(baseline, trials[3]['deliveries'])
        for trial in trials[:3]:
            delay = trial['config']['delay_ns']
            for row in trial['deliveries']:
                t = row['delivery_time_ns']
                if t < delay:
                    self.assertEqual(row['status'], 'missing_startup')
                else:
                    self.assertEqual(row['capture_time_ns'], t - delay)
                    self.assertEqual(row['age_ns'], delay)
                    self.assertEqual(row['image'], baseline[(t - delay) // 10]['image'])
        for trial in trials[3:]:
            for row, original in zip(trial['deliveries'], baseline):
                self.assertEqual((row['capture_time_ns'], row['age_ns']), (original['capture_time_ns'], 0))
        center = [trial['deliveries'][0]['image'][2][1] for trial in trials[3:]]
        self.assertGreater(center[0], center[1])
        self.assertGreater(center[1], center[2])
        self.assertGreater(trials[4]['deliveries'][0]['image'][2][2], 0)

    def test_kernel_identity_and_constant_boundary(self):
        image = [[3.0] * 3 for _ in range(3)]
        self.assertEqual(blur(image, 0), image)
        for row in blur(image, 1):
            for value in row:
                self.assertAlmostEqual(value, 3.0)
        with self.assertRaises(ValueError):
            blur(image, 2)


if __name__ == '__main__':
    unittest.main()
