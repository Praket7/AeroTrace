import unittest

from aerotrace.paired_statistics import summarize_pairs


def pair(pair_id, baseline, treatment, status='complete'):
    return {'pair_id': pair_id, 'status': status,
            'baseline': baseline, 'treatment': treatment}


class PairedStatisticsTests(unittest.TestCase):
    def test_known_paired_effect_and_standard_error(self):
        result = summarize_pairs([pair('a', 10, 12), pair('b', 10, 14), pair('c', 10, 16)])
        self.assertEqual(result['complete_pairs'], 3)
        self.assertAlmostEqual(result['mean_paired_difference'], 4)
        self.assertAlmostEqual(result['sample_sd_paired_difference'], 2)
        self.assertAlmostEqual(result['standard_error_of_mean_difference'], 2 / (3 ** .5))
        self.assertAlmostEqual(result['cohen_dz'], 2)

    def test_failed_and_missing_pairs_are_counted_not_analyzed(self):
        result = summarize_pairs([pair('ok', 2, 5), pair('missing', 1, None),
                                  pair('failed', None, None, 'failed')])
        self.assertEqual((result['pair_count'], result['complete_pairs'],
                          result['failed_pairs'], result['incomplete_pairs']), (3, 1, 1, 1))
        self.assertEqual(result['mean_paired_difference'], 3)
        self.assertIsNone(result['standard_error_of_mean_difference'])
        self.assertIsNone(result['cohen_dz'])

    def test_zero_variance_and_no_rows(self):
        same_shift = summarize_pairs([pair('a', 0, 2), pair('b', 3, 5)])
        self.assertEqual(same_shift['cohen_dz'], None)
        self.assertEqual(summarize_pairs([])['mean_paired_difference'], None)

    def test_invalid_values_and_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError):
            summarize_pairs([pair('a', True, 1)])
        with self.assertRaises(ValueError):
            summarize_pairs([pair('a', 0, 1), pair('a', 0, 2)])


if __name__ == '__main__':
    unittest.main()
