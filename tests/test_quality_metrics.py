from app.quality_metrics import (
    character_error_rate,
    exact_sequence_accuracy,
    mask_overlap,
    svg_validation_score,
    word_error_rate,
)


def test_character_and_word_error_rates_are_normalized():
    assert character_error_rate("north", "nort") == 0.2
    assert word_error_rate("north ridge", "north peak") == 0.5
    assert word_error_rate("North, Ridge!", "north ridge") == 0.0


def test_word_error_rate_counts_insertions_and_deletions():
    assert word_error_rate("north ridge", "north ridge valve") == 0.5
    assert word_error_rate("north ridge valve", "north valve") == round(1 / 3, 4)


def test_segmentation_overlap_metrics():
    score = mask_overlap([[1, 1], [0, 0]], [[1, 0], [0, 0]])
    assert score == {"iou": 0.5, "dice": 0.6667}


def test_segmentation_overlap_rejects_shape_mismatch():
    try:
        mask_overlap([[1, 0], [0, 1]], [[1, 0, 0, 1]])
    except ValueError as exc:
        assert "identical dimensions" in str(exc)
    else:
        raise AssertionError("Mismatched mask shapes were accepted.")


def test_braille_sequence_metric_requires_exact_unicode_match():
    assert exact_sequence_accuracy("⠁⠃⠉", "⠁⠃⠉") == {"exact_match": True, "cell_accuracy": 1.0}
    assert exact_sequence_accuracy("⠁⠃⠉", "⠁⠃") == {"exact_match": False, "cell_accuracy": 0.6667}


def test_svg_score_does_not_count_warnings_as_errors():
    assert svg_validation_score([], ["warning"]) == {
        "structurally_valid": True, "error_count": 0, "warning_count": 1,
    }
