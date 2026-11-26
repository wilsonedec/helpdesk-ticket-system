"""Min-heap used as the priority queue of waiting tickets."""


class MinHeap:
    """Binary min-heap stored in a list. Written by us, so no heapq.

    Each item is a tuple (priority, seq, ticket_id).
      priority: 1 = Urgent ... 4 = Low. The smaller number comes out first.
      seq:      order of arrival. When two tickets have the same priority,
                the one that arrived first comes out first (FIFO).

    For the item at index i:  parent = (i - 1) // 2,  children = 2i + 1 and 2i + 2.

    Complexity (n = number of tickets in the heap):
      peek                O(1)
      insert              O(log n)
      extract_min         O(log n)
      remove              O(n) to find the item, O(log n) to repair
      rank_of             O(n)
      ordered_ids(k)      O(n + k log n)
    Space: O(n).
    """

    def __init__(self):
        self.data = []

    def __len__(self):
        return len(self.data)

    def is_empty(self):
        return len(self.data) == 0

    # ---- ordering rule ----------------------------------------------------
    @staticmethod
    def _comes_before(a, b):
        """True if item a must be served before item b."""
        if a[0] != b[0]:
            return a[0] < b[0]
        return a[1] < b[1]

    # ---- repair steps -----------------------------------------------------
    def _swap(self, i, j):
        self.data[i], self.data[j] = self.data[j], self.data[i]

    def _sift_up(self, i):
        """Move the item at i up until its parent comes before it."""
        while i > 0:
            parent = (i - 1) // 2
            if not self._comes_before(self.data[i], self.data[parent]):
                break
            self._swap(i, parent)
            i = parent

    def _sift_down(self, i):
        """Move the item at i down until both children come after it."""
        size = len(self.data)
        while True:
            left = 2 * i + 1
            right = left + 1
            first = i
            if left < size and self._comes_before(self.data[left], self.data[first]):
                first = left
            if right < size and self._comes_before(self.data[right], self.data[first]):
                first = right
            if first == i:
                break
            self._swap(i, first)
            i = first

    # ---- public operations ------------------------------------------------
    def insert(self, priority, seq, ticket_id):
        self.data.append((priority, seq, ticket_id))
        self._sift_up(len(self.data) - 1)

    def peek(self):
        """The next ticket to serve, without removing it."""
        return self.data[0] if self.data else None

    def extract_min(self):
        """Remove and return the next ticket to serve."""
        if not self.data:
            return None
        top = self.data[0]
        last = self.data.pop()
        if self.data:
            self.data[0] = last
            self._sift_down(0)
        return top

    def remove(self, ticket_id):
        """Remove a ticket from anywhere in the heap. Returns False if it is not there."""
        index = -1
        for i in range(len(self.data)):
            if self.data[i][2] == ticket_id:
                index = i
                break
        if index == -1:
            return False
        last = self.data.pop()
        if index < len(self.data):
            self.data[index] = last
            self._sift_down(index)
            self._sift_up(index)
        return True

    def rank_of(self, priority, seq):
        """1-based place in line for an item. Counts how many items come before it."""
        target = (priority, seq)
        ahead = 0
        for item in self.data:
            if self._comes_before(item, target):
                ahead += 1
        return ahead + 1

    def ordered_ids(self, limit=None):
        """Ticket IDs in serving order, without changing this heap.

        Works on a copy and extracts from it (the same idea as heap sort),
        stopping early once `limit` IDs are collected.
        """
        copy = MinHeap()
        copy.data = list(self.data)
        result = []
        while copy.data and (limit is None or len(result) < limit):
            result.append(copy.extract_min()[2])
        return result
