"""Algorithms written from scratch for this project."""
from .kmp_search import build_failure_table, kmp_contains
from .merge_sort import merge_sort

__all__ = ["merge_sort", "kmp_contains", "build_failure_table"]
