from __future__ import annotations

import re
from typing import Any


def exact(left_val: Any, right_val: Any) -> float:
    if left_val is None or right_val is None:
        return 0.0
    return 1.0 if str(left_val).strip().lower() == str(right_val).strip().lower() else 0.0


def keyword_overlap(left_val: Any, right_val: Any) -> float:
    if not left_val or not right_val:
        return 0.0
    left_words = set(re.findall(r"\w+", str(left_val).lower()))
    right_words = set(re.findall(r"\w+", str(right_val).lower()))
    if not left_words or not right_words:
        return 0.0
    return len(left_words & right_words) / len(left_words | right_words)


SIGNAL_REGISTRY: dict[str, callable] = {
    "exact": exact,
    "keyword_overlap": keyword_overlap,
}
