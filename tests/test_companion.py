from app.companion import build_companion_worksheet


def test_companion_worksheet_discloses_draft_status_and_retains_source_labels():
    result = build_companion_worksheet(
        source_name="map.png", figure_number=2,
        labels=[{"text": "North | Ridge", "confidence": 93.5, "x": 1, "y": 2, "width": 3, "height": 4}],
    )
    assert "North \\| Ridge" in result
    assert "not emboss-ready" in result
    assert "Transcriber to complete" in result


def test_companion_includes_grade_unicode_and_ascii_as_unverified_draft():
    result = build_companion_worksheet(
        source_name="anatomy.png",
        figure_number=4,
        ueb_grade=2,
        labels=[{
            "text": "heart",
            "confidence": 98,
            "x": 1, "y": 2, "width": 3, "height": 4,
            "ueb_grade": 2,
            "ueb_table": "en-ueb-g2.ctb",
            "ueb_unicode": "⠓⠂",
            "braille_ascii": "H",
        }],
    )
    assert "Requested UEB grade: **Grade 2**" in result
    assert "UEB Grade 2: ⠓⠂" in result
    assert "Braille ASCII: H" in result
    assert "human verification required" in result
    assert "not emboss-ready" in result
