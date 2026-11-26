"""Merge sort, used to order the In progress and Resolved lists."""


def merge_sort(items, key=lambda x: x, descending=False):
    """Return a new sorted list. Stable: equal items keep their original order.

    Splits the list in half, sorts each half, then merges the two sorted halves.

    Complexity: O(n log n) time in the best, average and worst case.
                O(n) extra space for the merged lists.
    """
    if len(items) <= 1:
        return list(items)

    middle = len(items) // 2
    left = merge_sort(items[:middle], key, descending)
    right = merge_sort(items[middle:], key, descending)

    merged = []
    i = 0
    j = 0
    while i < len(left) and j < len(right):
        if descending:
            take_left = key(left[i]) >= key(right[j])
        else:
            take_left = key(left[i]) <= key(right[j])
        if take_left:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged
