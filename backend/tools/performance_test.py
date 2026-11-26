"""Timing test that backs up the Big-O claims with real numbers.

It builds its own fresh structures, so it never touches the live tickets.
"""
import random
import time

from ..data_structures import HashTable, MinHeap


def _ms(start):
    return round((time.perf_counter() - start) * 1000, 2)


def run(sizes=(1000, 5000, 10000), lookups=1000, seed=7):
    """For each size n, time the heap, the hash table, and a plain list scan."""
    rng = random.Random(seed)
    rows = []
    for n in sizes:
        entries = [(rng.randint(1, 4), i, f"T-{1000 + i}") for i in range(1, n + 1)]

        heap = MinHeap()
        start = time.perf_counter()
        for priority, seq, ticket_id in entries:
            heap.insert(priority, seq, ticket_id)
        heap_insert = _ms(start)

        start = time.perf_counter()
        while not heap.is_empty():
            heap.extract_min()
        heap_extract = _ms(start)

        table = HashTable()
        start = time.perf_counter()
        for _, _, ticket_id in entries:
            table.put(ticket_id, ticket_id)
        table_put = _ms(start)

        targets = [rng.choice(entries)[2] for _ in range(lookups)]

        start = time.perf_counter()
        for target in targets:
            table.get(target)
        table_lookup = _ms(start)

        # What we would do without a hash table: check one ticket after another.
        start = time.perf_counter()
        for target in targets:
            for _, _, ticket_id in entries:
                if ticket_id == target:
                    break
        list_scan = _ms(start)

        rows.append({
            "tickets": n,
            "heap_insert_ms": heap_insert,
            "heap_extract_ms": heap_extract,
            "table_put_ms": table_put,
            "table_lookup_ms": table_lookup,
            "list_scan_ms": list_scan,
            "lookups": lookups,
        })
    return rows
