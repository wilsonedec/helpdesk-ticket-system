"""Doubly linked list used for the activity log."""


class _Node:
    """One item of the list: its value, and the links to the item before it and after it."""
    __slots__ = ("value", "prev", "next")

    def __init__(self, value):
        self.value = value
        self.prev = None
        self.next = None


class DoublyLinkedList:
    """Keeps the newest entry at the head and the oldest at the tail.

    New entries are added at the head and old entries are dropped from the tail,
    both in constant time because we keep a pointer to each end.

    Complexity: push_front O(1), pop_back O(1), items(k) O(k), clear O(1).
    Space: O(n).
    """

    def __init__(self):
        self.head = None
        self.tail = None
        self.size = 0

    def __len__(self):
        return self.size

    def push_front(self, value):
        """Add a value at the front (the newest end). O(1)."""
        node = _Node(value)
        if self.head is None:
            self.head = node
            self.tail = node
        else:
            node.next = self.head
            self.head.prev = node
            self.head = node
        self.size += 1

    def pop_back(self):
        """Remove and return the oldest entry, or None if the list is empty."""
        if self.tail is None:
            return None
        node = self.tail
        self.tail = node.prev
        if self.tail is None:
            self.head = None
        else:
            self.tail.next = None
        self.size -= 1
        return node.value

    def items(self, limit=None):
        """Entries from newest to oldest."""
        result = []
        node = self.head
        while node is not None and (limit is None or len(result) < limit):
            result.append(node.value)
            node = node.next
        return result

    def clear(self):
        self.head = None
        self.tail = None
        self.size = 0
