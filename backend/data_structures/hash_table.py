"""Hash table used to find a ticket by its ID."""


class _Node:
    """One entry in a bucket's chain."""
    __slots__ = ("key", "value", "next")

    def __init__(self, key, value, next_node=None):
        self.key = key
        self.value = value
        self.next = next_node


class HashTable:
    """Hash table with separate chaining. Written by us, so no dict.

    Keys are strings. Each bucket holds a linked chain of nodes. Two keys that
    land in the same bucket (a collision) simply share the chain.
    When the load factor passes 0.75 the table doubles its buckets and
    re-places every entry, which keeps the chains short.

    Complexity (n = entries, m = buckets):
      put / get / remove   O(1) on average, O(n) worst case (all keys in one chain)
      resize               O(n), but it happens rarely, so put stays O(1) amortized
      values               O(n + m)
    Space: O(n + m).
    """

    LOAD_LIMIT = 0.75

    def __init__(self, capacity=16):
        self.buckets = [None] * capacity
        self.size = 0

    def __len__(self):
        return self.size

    def _bucket_index(self, key):
        """djb2 hash: h = h * 33 + character. We do not use Python's built-in hash()."""
        h = 5381
        for ch in key:
            h = ((h * 33) + ord(ch)) & 0xFFFFFFFF
        return h % len(self.buckets)

    def put(self, key, value):
        """Add a key, or replace its value if it already exists."""
        i = self._bucket_index(key)
        node = self.buckets[i]
        while node is not None:
            if node.key == key:
                node.value = value
                return
            node = node.next
        self.buckets[i] = _Node(key, value, self.buckets[i])
        self.size += 1
        if self.size / len(self.buckets) > self.LOAD_LIMIT:
            self._resize()

    def get(self, key, default=None):
        node = self.buckets[self._bucket_index(key)]
        while node is not None:
            if node.key == key:
                return node.value
            node = node.next
        return default

    def contains(self, key):
        node = self.buckets[self._bucket_index(key)]
        while node is not None:
            if node.key == key:
                return True
            node = node.next
        return False

    def remove(self, key):
        """Remove a key. Returns False if it was not there."""
        i = self._bucket_index(key)
        node = self.buckets[i]
        previous = None
        while node is not None:
            if node.key == key:
                if previous is None:
                    self.buckets[i] = node.next
                else:
                    previous.next = node.next
                self.size -= 1
                return True
            previous = node
            node = node.next
        return False

    def values(self):
        """Every stored value, in no particular order."""
        for head in self.buckets:
            node = head
            while node is not None:
                yield node.value
                node = node.next

    def _resize(self):
        """Double the number of buckets and put every key in its new bucket, so the chains stay short."""
        old_buckets = self.buckets
        self.buckets = [None] * (len(old_buckets) * 2)
        self.size = 0
        for head in old_buckets:
            node = head
            while node is not None:
                self.put(node.key, node.value)
                node = node.next

    def stats(self):
        """Numbers used by the 'How it works' panel."""
        longest = 0
        for head in self.buckets:
            length = 0
            node = head
            while node is not None:
                length += 1
                node = node.next
            if length > longest:
                longest = length
        return {
            "buckets": len(self.buckets),
            "stored": self.size,
            "load": round(self.size / len(self.buckets), 2),
            "longest_chain": longest,
        }
