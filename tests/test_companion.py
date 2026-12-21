from app.companion import build_companion_worksheet


def test_companion_worksheet_discloses_draft_status_and_retains_source_labels():
    result = build_companion_worksheet(
        source_name="map.png", figure_number=2,
        labels=[{"text": "North | Ridge", "confidence": 93.5, "x": 1, "y": 2, "width": 3, "height": 4}],
    )
    assert "North \\| Ridge" in result
    assert "not emboss-ready" in result
    assert "Transcriber to complete" in result
