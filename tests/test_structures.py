"""Tests for the data structures we wrote ourselves."""
import random
import unittest

from backend.data_structures import DoublyLinkedList, HashTable, MinHeap, Stack


class MinHeapTests(unittest.TestCase):
    def test_serves_most_urgent_first(self):
        heap = MinHeap()
        heap.insert(4, 1, "T-1001")
        heap.insert(1, 2, "T-1002")
        heap.insert(3, 3, "T-1003")
        self.assertEqual(heap.extract_min()[2], "T-1002")
        self.assertEqual(heap.extract_min()[2], "T-1003")
        self.assertEqual(heap.extract_min()[2], "T-1001")

    def test_same_priority_is_first_come_first_served(self):
        heap = MinHeap()
        for seq in (5, 2, 9, 1, 7):
            heap.insert(2, seq, f"T-{1000 + seq}")
        order = [heap.extract_min()[1] for _ in range(5)]
        self.assertEqual(order, [1, 2, 5, 7, 9])

    def test_empty_heap(self):
        heap = MinHeap()
        self.assertIsNone(heap.peek())
        self.assertIsNone(heap.extract_min())
        self.assertTrue(heap.is_empty())

    def test_peek_does_not_remove(self):
        heap = MinHeap()
        heap.insert(2, 1, "T-1001")
        self.assertEqual(heap.peek()[2], "T-1001")
        self.assertEqual(len(heap), 1)

    def test_remove_from_the_middle_keeps_order(self):
        heap = MinHeap()
        for seq in range(1, 21):
            heap.insert(1 + seq % 4, seq, f"T-{1000 + seq}")
        self.assertTrue(heap.remove("T-1010"))
        self.assertFalse(heap.remove("T-1010"))
        ids = heap.ordered_ids()
        self.assertNotIn("T-1010", ids)
        self.assertEqual(len(ids), 19)

    def test_matches_python_sorted_on_random_data(self):
        rng = random.Random(1)
        items = [(rng.randint(1, 4), seq, f"T-{seq}") for seq in range(1, 501)]
        heap = MinHeap()
        for item in items:
            heap.insert(*item)
        expected = [t[2] for t in sorted(items)]
        self.assertEqual(heap.ordered_ids(), expected)

    def test_ordered_ids_does_not_change_the_heap(self):
        heap = MinHeap()
        for seq in range(1, 11):
            heap.insert(1 + seq % 3, seq, f"T-{seq}")
        before = list(heap.data)
        heap.ordered_ids(limit=4)
        self.assertEqual(heap.data, before)

    def test_ordered_ids_limit(self):
        heap = MinHeap()
        for seq in range(1, 11):
            heap.insert(2, seq, f"T-{seq}")
        self.assertEqual(heap.ordered_ids(limit=3), ["T-1", "T-2", "T-3"])

    def test_rank_of(self):
        heap = MinHeap()
        heap.insert(1, 1, "a")
        heap.insert(3, 2, "b")
        heap.insert(1, 3, "c")
        self.assertEqual(heap.rank_of(1, 1), 1)
        self.assertEqual(heap.rank_of(1, 3), 2)
        self.assertEqual(heap.rank_of(3, 2), 3)


class HashTableTests(unittest.TestCase):
    def test_put_get_update_remove(self):
        table = HashTable()
        table.put("T-1001", {"n": 1})
        self.assertEqual(table.get("T-1001"), {"n": 1})
        table.put("T-1001", {"n": 2})
        self.assertEqual(table.get("T-1001"), {"n": 2})
        self.assertEqual(len(table), 1)
        self.assertTrue(table.remove("T-1001"))
        self.assertFalse(table.remove("T-1001"))
        self.assertIsNone(table.get("T-1001"))

    def test_collisions_share_a_bucket_and_still_work(self):
        table = HashTable(capacity=1)
        table.LOAD_LIMIT = 1000  # stop the table from resizing so everything collides
        for i in range(30):
            table.put(f"K{i}", i)
        self.assertEqual(table.stats()["longest_chain"], 30)
        for i in range(30):
            self.assertEqual(table.get(f"K{i}"), i)
        self.assertTrue(table.remove("K15"))
        self.assertIsNone(table.get("K15"))
        self.assertEqual(table.get("K16"), 16)

    def test_resize_keeps_every_entry(self):
        table = HashTable(capacity=4)
        for i in range(1000):
            table.put(f"T-{i}", i)
        self.assertGreater(len(table.buckets), 4)
        self.assertEqual(len(table), 1000)
        for i in range(1000):
            self.assertEqual(table.get(f"T-{i}"), i)
        self.assertLessEqual(table.stats()["load"], 0.75)

    def test_values_and_contains(self):
        table = HashTable()
        for i in range(50):
            table.put(str(i), i)
        self.assertEqual(sorted(table.values()), list(range(50)))
        self.assertTrue(table.contains("7"))
        self.assertFalse(table.contains("nope"))


class StackTests(unittest.TestCase):
    def test_last_in_first_out(self):
        stack = Stack()
        stack.push("a")
        stack.push("b")
        self.assertEqual(stack.peek(), "b")
        self.assertEqual(stack.pop(), "b")
        self.assertEqual(stack.pop(), "a")
        self.assertIsNone(stack.pop())
        self.assertTrue(stack.is_empty())

    def test_clear(self):
        stack = Stack()
        stack.push(1)
        stack.clear()
        self.assertEqual(len(stack), 0)


class DoublyLinkedListTests(unittest.TestCase):
    def test_newest_first_and_drop_oldest(self):
        log = DoublyLinkedList()
        for n in range(1, 6):
            log.push_front(n)
        self.assertEqual(log.items(), [5, 4, 3, 2, 1])
        self.assertEqual(log.items(limit=2), [5, 4])
        self.assertEqual(log.pop_back(), 1)
        self.assertEqual(log.items(), [5, 4, 3, 2])
        self.assertEqual(len(log), 4)

    def test_empty_and_single_item(self):
        log = DoublyLinkedList()
        self.assertIsNone(log.pop_back())
        log.push_front("x")
        self.assertEqual(log.pop_back(), "x")
        self.assertEqual(log.items(), [])
        self.assertIsNone(log.head)
        self.assertIsNone(log.tail)


if __name__ == "__main__":
    unittest.main()
