"""Limiting how often something can be tried (for example, how many codes one computer can ask for in an hour)."""
import time

from ...data_structures import HashTable


class RateLimiter:
    """Allows `limit` tries per `seconds` for each key (for example, for each computer).

    The times of the recent tries are kept in a hash table, so each check is O(1) on average.
    """

    def __init__(self, limit, seconds, clock=time.monotonic):
        self._limit = limit
        self._seconds = seconds
        self._clock = clock
        self._tries = HashTable()      # key -> list of times

    def allow(self, key):
        """True if this key may do it now. Every call that is allowed is counted."""
        now = self._clock()
        recent = [t for t in (self._tries.get(key) or []) if now - t < self._seconds]
        if len(recent) >= self._limit:
            self._tries.put(key, recent)
            return False
        recent.append(now)
        self._tries.put(key, recent)
        return True
