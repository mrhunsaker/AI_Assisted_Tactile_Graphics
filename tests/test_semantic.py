from app.semantic import _add_ocr_overlap_hints, _normalize_regions


def test_florence_regions_are_clipped_and_marked_unverified():
    regions = _normalize_regions(
        {
            "labels": ["  left   ventricle ", "invalid", ""],
            "bboxes": [[-10, 4, 50, 40], [20, 20, 20, 30], [1, 1, 5, 5]],
        },
        width=100,
        height=80,
    )

    assert len(regions) == 1
    assert regions[0]["description"] == "left ventricle"
    assert regions[0]["bbox"] == {"x": 0.0, "y": 4.0, "width": 50.0, "height": 36.0}
    assert regions[0]["review_status"] == "unverified"


def test_ocr_overlap_is_only_a_geometric_hint():
    regions = _normalize_regions(
        {"labels": ["a chamber"], "bboxes": [[10, 10, 60, 60]]},
        width=100,
        height=100,
    )
    _add_ocr_overlap_hints(
        regions,
        [{"text": "Left ventricle", "x": 20, "y": 20, "width": 15, "height": 8}],
    )

    assert regions[0]["ocr_overlap_hints"][0]["text"] == "Left ventricle"
    assert "not a confirmed" in regions[0]["ocr_overlap_hints"][0]["basis"]


def test_ocr_nonoverlap_does_not_create_hint():
    regions = _normalize_regions(
        {"labels": ["a chamber"], "bboxes": [[10, 10, 60, 60]]},
        width=100,
        height=100,
    )
    _add_ocr_overlap_hints(
        regions,
        [{"text": "Distant label", "x": 80, "y": 80, "width": 10, "height": 8}],
    )

    assert regions[0]["ocr_overlap_hints"] == []


def test_region_limit_counts_only_valid_normalized_regions():
    from app.semantic import _MAX_REGIONS

    labels = [""] + [f"region {i}" for i in range(_MAX_REGIONS + 2)]
    boxes = [[0, 0, 0, 0]] + [[i, 1, i + 1, 2] for i in range(_MAX_REGIONS + 2)]
    regions = _normalize_regions({"labels": labels, "bboxes": boxes}, 1000, 100)

    assert len(regions) == _MAX_REGIONS
    assert regions[-1]["description"] == f"region {_MAX_REGIONS - 1}"
