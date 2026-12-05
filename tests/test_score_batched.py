"""Known-answer checks for batch planning and left padding (no GPU, no model)."""
import unittest

from scripts import score_batched as batched


class PlanBatchesTests(unittest.TestCase):
    def setUp(self):
        self.lengths = [5, 3, 5, 8, 3, 5, 20, 3]
        self.ids = ["r%d" % i for i in range(len(self.lengths))]

    def plan(self, **overrides):
        options = dict(token_budget=24, max_rows=10, max_pad=1024, order_seed="0")
        options.update(overrides)
        return batched.plan_batches(self.lengths, self.ids, **options)

    def test_every_row_once_and_limits_hold(self):
        batches = self.plan()
        self.assertEqual(sorted(i for batch in batches for i in batch), list(range(8)))
        for batch in batches:
            longest = max(self.lengths[i] for i in batch)
            self.assertLessEqual(longest * len(batch), 24)
        # Sorted lengths 3,3,3,5,5,5,8,20 under a 24-token budget: [3,3,3,5] costs 20; adding 5 would cost 25.
        self.assertEqual([sorted(self.lengths[i] for i in batch) for batch in batches], [[3, 3, 3, 5], [5, 5, 8], [20]])

    def test_no_padding_gives_exact_length_batches(self):
        batches = self.plan(max_pad=0)
        self.assertEqual([sorted(self.lengths[i] for i in batch) for batch in batches], [[3, 3, 3], [5, 5, 5], [8], [20]])

    def test_row_limit(self):
        self.assertEqual([len(batch) for batch in self.plan(max_rows=2, max_pad=0)], [2, 1, 2, 1, 1, 1])

    def test_seed_changes_companions_but_not_batch_shapes(self):
        lengths = [4] * 12
        ids = ["x%d" % i for i in range(12)]
        first = batched.plan_batches(lengths, ids, 16, 10, 0, "0")
        second = batched.plan_batches(lengths, ids, 16, 10, 0, "1")
        self.assertEqual([len(b) for b in first], [len(b) for b in second])
        self.assertEqual([len(b) for b in first], [4, 4, 4])
        self.assertNotEqual(first, second)
        self.assertEqual(first, batched.plan_batches(lengths, ids, 16, 10, 0, "0"))  # deterministic

    def test_invalid_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            self.plan(token_budget=19)  # shorter than the longest row
        with self.assertRaises(ValueError):
            batched.plan_batches([3, 3], ["a", "a"], 16, 4, 0, "0")  # duplicate ids


class PadLeftTests(unittest.TestCase):
    def test_left_padding_mask_and_positions(self):
        ids, mask, positions, padded = batched.pad_left([[7, 8, 9], [5]], pad_id=0)
        self.assertEqual(ids, [[7, 8, 9], [0, 0, 5]])
        self.assertEqual(mask, [[1, 1, 1], [0, 0, 1]])
        self.assertEqual(positions, [[0, 1, 2], [0, 0, 0]])
        self.assertTrue(padded)
        self.assertEqual([row[-1] for row in ids], [9, 5])  # the final position is each row's last real token

    def test_equal_lengths_are_not_padded(self):
        ids, mask, positions, padded = batched.pad_left([[1, 2], [3, 4]])
        self.assertFalse(padded)
        self.assertEqual((ids, mask, positions), ([[1, 2], [3, 4]], [[1, 1], [1, 1]], [[0, 1], [0, 1]]))


class ParsePassTests(unittest.TestCase):
    def test_pass_specifications(self):
        self.assertEqual(batched.parse_pass("6.0:1024:0"), dict(threshold=6.0, max_pad=1024, seed="0", label="t6.0-pad1024-s0"))
        self.assertEqual(batched.parse_pass("none:0:3"), dict(threshold=None, max_pad=0, seed="3", label="tnone-pad0-s3"))
        self.assertEqual(batched.parse_pass("0:1024:1")["threshold"], 0.0)
        with self.assertRaises(ValueError):
            batched.parse_pass("six:0:0")


if __name__ == "__main__":
    unittest.main()
