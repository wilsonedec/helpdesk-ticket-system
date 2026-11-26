"""Knuth-Morris-Pratt search, used for the keyword search box."""


def build_failure_table(pattern):
    """For each position, the length of the longest prefix of `pattern`
    that is also a suffix ending at that position. Built once per search: O(m)."""
    table = [0] * len(pattern)
    k = 0
    for i in range(1, len(pattern)):
        while k > 0 and pattern[i] != pattern[k]:
            k = table[k - 1]
        if pattern[i] == pattern[k]:
            k += 1
        table[i] = k
    return table


def kmp_contains(text, pattern, table=None):
    """True if `pattern` appears anywhere inside `text`.

    Pass a table from build_failure_table when checking many texts for the
    same pattern, so the table is not rebuilt every time.

    Complexity: O(n + m) time for a text of length n and a pattern of length m.
                A plain scan can take O(n * m). Space: O(m) for the table.
    """
    if pattern == "":
        return True
    if table is None:
        table = build_failure_table(pattern)
    k = 0
    for ch in text:
        while k > 0 and ch != pattern[k]:
            k = table[k - 1]
        if ch == pattern[k]:
            k += 1
        if k == len(pattern):
            return True
    return False
