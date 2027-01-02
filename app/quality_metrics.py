"""Deterministic metrics used by the versioned tactile-graphics evaluation suite."""
from __future__ import annotations

import re
from collections.abc import Iterable


def edit_distance(reference: str, candidate: str) -> int:
    """Compute Levenshtein distance with O(min(n, m)) memory."""
    if len(reference) < len(candidate):
        reference, candidate = candidate, reference
    previous = list(range(len(candidate) + 1))
    for row, left in enumerate(reference, start=1):
        current = [row]
        for column, right in enumerate(candidate, start=1):
            current.append(min(
                current[-1] + 1, previous[column] + 1,
                previous[column - 1] + (left != right),
            ))
        previous = current
    return previous[-1]


def character_error_rate(reference: str, candidate: str) -> float:
    """Return normalized character edit distance; empty reference is exact-only."""
    if not reference:
        return 0.0 if not candidate else 1.0
    return round(edit_distance(reference, candidate) / len(reference), 4)


def word_error_rate(reference: str, candidate: str) -> float:
    """Return normalized word-level edit distance after case/punctuation normalization."""
    tokenize = lambda value: re.findall(r"\w+", value.casefold(), flags=re.UNICODE)
    expected, actual = tokenize(reference), tokenize(candidate)
    if not expected:
        return 0.0 if not actual else 1.0
    previous = list(range(len(actual) + 1))
    for row, left in enumerate(expected, start=1):
        current = [row]
        for column, right in enumerate(actual, start=1):
            current.append(min(current[-1] + 1, previous[column] + 1, previous[column - 1] + (left != right)))
        previous = current
    return round(previous[-1] / len(expected), 4)


def mask_overlap(reference: Iterable[Iterable[bool]], candidate: Iterable[Iterable[bool]]) -> dict[str, float]:
    """Return pixel IoU and Dice for same-shaped binary masks."""
    reference_rows = [list(row) for row in reference]
    candidate_rows = [list(row) for row in candidate]
    if (
        not reference_rows or not candidate_rows
        or len(reference_rows) != len(candidate_rows)
        or any(len(left) != len(right) for left, right in zip(reference_rows, candidate_rows, strict=True))
        or not reference_rows[0]
        or any(len(row) != len(reference_rows[0]) for row in reference_rows + candidate_rows)
    ):
        raise ValueError("Segmentation masks must be non-empty and have identical dimensions.")
    expected = [bool(value) for row in reference_rows for value in row]
    actual = [bool(value) for row in candidate_rows for value in row]
    intersection = sum(left and right for left, right in zip(expected, actual, strict=True))
    union = sum(left or right for left, right in zip(expected, actual, strict=True))
    total = sum(expected) + sum(actual)
    iou = intersection / union if union else 1.0
    dice = 2 * intersection / total if total else 1.0
    return {"iou": round(iou, 4), "dice": round(dice, 4)}


def exact_sequence_accuracy(reference: str, candidate: str) -> dict[str, float | bool]:
    """Score an exact Braille Unicode sequence without re-translating its contents."""
    distance = edit_distance(reference, candidate)
    accuracy = 1.0 if not reference and not candidate else max(0.0, 1 - distance / max(1, len(reference)))
    return {"exact_match": reference == candidate, "cell_accuracy": round(accuracy, 4)}


def svg_validation_score(errors: Iterable[object], warnings: Iterable[object] = ()) -> dict[str, object]:
    """Summarize validator output without equating a clean report with tactile correctness."""
    error_count = len(list(errors))
    warning_count = len(list(warnings))
    return {
        "structurally_valid": error_count == 0,
        "error_count": error_count,
        "warning_count": warning_count,
    }
