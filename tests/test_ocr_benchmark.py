from app.ocr_benchmark import score_ocr_text


def test_ocr_text_score_normalizes_case_and_punctuation():
    score = score_ocr_text("North Ridge, 12", "north ridge 12")
    assert score["precision"] == 1.0
    assert score["recall"] == 1.0
    assert score["f1"] == 1.0


def test_ocr_text_score_reports_missing_and_extra_tokens():
    score = score_ocr_text("north ridge", "north peak")
    assert score["matched_tokens"] == 1
    assert score["precision"] == 0.5
    assert score["recall"] == 0.5
