import unittest

from scripts.perturbation_sweep import blur, run
from aerotrace.sensor_noise import add_uniform_noise


class PerturbationSweepTest(unittest.TestCase):
    def test_separate_reproducible_trials(self):
        result = run()
        self.assertEqual(result, run())
        trials = result['trials']
        self.assertEqual([t['config']['delay_ns'] for t in trials[:3]], [0, 10, 20])
        self.assertEqual([t['config']['sigma_px'] for t in trials[3:6]], [0, 0.5, 1])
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
        for trial in trials[3:6]:
            for row, original in zip(trial['deliveries'], baseline):
                self.assertEqual((row['capture_time_ns'], row['age_ns']), (original['capture_time_ns'], 0))
        center = [trial['deliveries'][0]['image'][2][1] for trial in trials[3:6]]
        self.assertGreater(center[0], center[1])
        self.assertGreater(center[1], center[2])
        self.assertGreater(trials[4]['deliveries'][0]['image'][2][2], 0)
        noise = trials[6]
        self.assertEqual(noise['config']['kind'], 'noise')
        for index, (row, original) in enumerate(zip(noise['deliveries'], baseline)):
            self.assertEqual(row['original_image'], original['image'])
            self.assertEqual(row['seed'], 86 + index)
            self.assertEqual(row['image'], add_uniform_noise(row['original_image'], seed=row['seed'], amplitude=2.0))
            self.assertEqual((row['capture_time_ns'], row['age_ns']), (original['capture_time_ns'], 0))

    def test_noise_repeatability_and_preservation(self):
        image = [[1.0, 2.0], [3.0, 4.0]]
        original = [row[:] for row in image]
        result = add_uniform_noise(image, seed=42, amplitude=2)
        self.assertEqual(result, add_uniform_noise(image, seed=42, amplitude=2))
        self.assertNotEqual(result, add_uniform_noise(image, seed=43, amplitude=2))
        self.assertEqual(image, original)
        self.assertTrue(all(abs(a - b) <= 2 for row, source in zip(result, image) for a, b in zip(row, source)))
        self.assertEqual(add_uniform_noise(image, seed=0, amplitude=0), image)
        result[0][0] = 99
        self.assertEqual(image, original)
        for bad in ([], [[]], [[1], [1, 2]], [[float('nan')]]):
            with self.assertRaises(ValueError): add_uniform_noise(bad, seed=0, amplitude=1)
        for seed, amplitude in ((-1, 1), (True, 1), (0, -1), (0, float('inf'))):
            with self.assertRaises(ValueError): add_uniform_noise(image, seed=seed, amplitude=amplitude)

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
