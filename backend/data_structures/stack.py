"""Stack used for the Undo button."""


class Stack:
    """Last in, first out. Only the top of the stack is ever touched.

    Complexity: push, pop, peek are all O(1). Space: O(n).
    """

    def __init__(self):
        self._items = []

    def __len__(self):
        return len(self._items)

    def is_empty(self):
        return len(self._items) == 0

    def push(self, item):
        self._items.append(item)

    def pop(self):
        """Remove and return the top item, or None if the stack is empty."""
        if not self._items:
            return None
        return self._items.pop()

    def peek(self):
        """The top item without removing it, or None if the stack is empty."""
        if not self._items:
            return None
        return self._items[-1]

    def clear(self):
        self._items = []
