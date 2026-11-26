"""Tests for merge sort, KMP search and the timing test."""
import random
import unittest

from backend.tools import performance_test
from backend.algorithms import build_failure_table, kmp_contains, merge_sort


class MergeSortTests(unittest.TestCase):
    def test_matches_python_sorted(self):
        rng = random.Random(3)
        data = [rng.randint(0, 1000) for _ in range(1000)]
        self.assertEqual(merge_sort(data), sorted(data))

    def test_descending(self):
        self.assertEqual(merge_sort([3, 1, 2], descending=True), [3, 2, 1])

    def test_small_inputs(self):
        self.assertEqual(merge_sort([]), [])
        self.assertEqual(merge_sort([7]), [7])

    def test_does_not_change_the_original(self):
        data = [3, 1, 2]
        merge_sort(data)
        self.assertEqual(data, [3, 1, 2])

    def test_is_stable(self):
        rows = [("a", 1), ("b", 1), ("c", 0), ("d", 1)]
        result = merge_sort(rows, key=lambda r: r[1])
        self.assertEqual([r[0] for r in result], ["c", "a", "b", "d"])

    def test_sort_by_key(self):
        rows = [{"seq": 3}, {"seq": 1}, {"seq": 2}]
        self.assertEqual([r["seq"] for r in merge_sort(rows, key=lambda r: r["seq"])], [1, 2, 3])


class KmpTests(unittest.TestCase):
    def test_failure_table(self):
        self.assertEqual(build_failure_table("ababaca"), [0, 0, 1, 2, 3, 0, 1])

    def test_finds_and_misses(self):
        self.assertTrue(kmp_contains("projector in room 305", "room"))
        self.assertTrue(kmp_contains("abc", "abc"))
        self.assertFalse(kmp_contains("projector", "printer"))
        self.assertFalse(kmp_contains("ab", "abc"))

    def test_overlapping_pattern(self):
        self.assertTrue(kmp_contains("aaaaab", "aaab"))
        self.assertTrue(kmp_contains("abababc", "ababc"))

    def test_empty_pattern_matches(self):
        self.assertTrue(kmp_contains("anything", ""))

    def test_agrees_with_python_in_operator(self):
        rng = random.Random(5)
        for _ in range(500):
            text = "".join(rng.choice("abc") for _ in range(rng.randint(0, 30)))
            pattern = "".join(rng.choice("abc") for _ in range(rng.randint(1, 4)))
            self.assertEqual(kmp_contains(text, pattern), pattern in text)


class PerformanceTestTests(unittest.TestCase):
    def test_returns_one_row_per_size(self):
        rows = performance_test.run(sizes=(100, 200), lookups=50)
        self.assertEqual([r["tickets"] for r in rows], [100, 200])
        for row in rows:
            self.assertGreaterEqual(row["heap_insert_ms"], 0)


if __name__ == "__main__":
    unittest.main()
