"""Pagination helper utilities."""
import math


def compute_total_pages(total: int, page_size: int) -> int:
    """Compute total page count for positive page_size."""
    if total <= 0:
        return 0
    return math.ceil(total / page_size)
