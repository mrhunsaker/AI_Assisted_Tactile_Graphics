from defusedxml import ElementTree as ET

import pytest

from app.geometry_editor import (
    edit_svg_element,
    ensure_editable_ids,
    inspect_editable_elements,
)


SVG = """<?xml version="1.0"?>
<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100">
  <!-- Keep this comment and the namespace declaration untouched. -->
  <g id="art">
    <path id="primary-line" d="M 10 10 L 90 10" stroke="#000000" stroke-width="1"/>
    <circle id="point-a" cx="20" cy="30" r="3" fill="#112233"/>
    <rect id="area-a" x="10" y="40" width="30" height="20" fill="#eeeeee" opacity="0.8"/>
    <ellipse id="ellipse-a" cx="60" cy="60" rx="8" ry="4"/>
    <line id="lead-a" x1="2" y1="2" x2="8" y2="8"/>
    <polygon id="area-b" points="1,1 8,1 8,8"/>
  </g>
</svg>
"""


def parse(svg):
    return ET.fromstring(svg)


def by_id(svg, element_id):
    return next(node for node in parse(svg).iter() if node.get("id") == element_id)


def test_inspect_lists_supported_identified_geometry_and_attributes():
    items = inspect_editable_elements(SVG)
    assert [item["id"] for item in items] == [
        "primary-line", "point-a", "area-a", "ellipse-a", "lead-a", "area-b"
    ]
    assert items[0]["tag"] == "path"
    assert "stroke-width" in items[0]["attributes"]
    assert "r" in next(item for item in items if item["id"] == "point-a")["attributes"]


def test_edit_path_style_preserves_path_and_unrelated_xml():
    edited = edit_svg_element(
        SVG, "primary-line", {"stroke-width": 2.5, "stroke": "#ff0000"}
    )
    path = by_id(edited, "primary-line")
    assert path.get("stroke-width") == "2.5"
    assert path.get("stroke") == "#ff0000"
    assert 'd="M 10 10 L 90 10"' in edited
    assert "<!-- Keep this comment" in edited
    assert 'width="100mm"' in edited


def test_edit_point_position_and_radius():
    edited = edit_svg_element(
        SVG, "point-a", {"cx": 24, "cy": 35, "r": 4.5}
    )
    point = by_id(edited, "point-a")
    assert point.get("cx") == "24"
    assert point.get("cy") == "35"
    assert point.get("r") == "4.5"


def test_edit_area_dimensions_opacity_and_fill():
    edited = edit_svg_element(
        SVG, "area-a",
        {"x": 12, "y": 42, "width": 28, "height": 18, "opacity": 0.5, "fill": "#abc"},
    )
    area = by_id(edited, "area-a")
    assert area.get("x") == "12"
    assert area.get("width") == "28"
    assert area.get("opacity") == "0.5"
    assert area.get("fill") == "#abc"


def test_translate_and_scale_append_transform_without_changing_geometry():
    edited = edit_svg_element(
        SVG, "primary-line",
        {"translate_x": 2.5, "translate_y": -1, "scale_x": 1.2, "scale_y": 0.8},
    )
    line = by_id(edited, "primary-line")
    assert line.get("transform") == "translate(2.5000 -1.0000) scale(1.200000 0.800000)"
    assert line.get("d") == "M 10 10 L 90 10"


def test_transform_composes_with_existing_transform():
    source = SVG.replace(
        '<circle id="point-a"', '<circle id="point-a" transform="rotate(10)"'
    )
    edited = edit_svg_element(source, "point-a", {"translate_x": 2})
    assert by_id(edited, "point-a").get("transform") == (
        "translate(2.0000 0.0000) scale(1.000000 1.000000) rotate(10)"
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"r": 0},
        {"width": -1},
        {"opacity": 1.1},
        {"cx": float("nan")},
        {"cy": float("inf")},
        {"stroke-width": 0},
        {"fill": "url(https://evil.example/x)"},
        {"fill": "#1234567"},
        {"stroke": "red;stroke-width:99"},
        {"href": "https://evil.example"},
        {"scale_x": 0},
        {"scale_y": 11},
        {"translate_x": float("inf")},
    ],
)
def test_invalid_values_and_unsupported_properties_are_rejected(changes):
    with pytest.raises(ValueError):
        edit_svg_element(SVG, "point-a", changes)


def test_duplicate_ids_are_not_editable_or_listed():
    duplicate = SVG.replace(
        '<rect id="area-a"', '<rect id="point-a"'
    )
    assert all(item["id"] != "point-a" for item in inspect_editable_elements(duplicate))
    with pytest.raises(ValueError, match="duplicated"):
        edit_svg_element(duplicate, "point-a", {"r": 4})


def test_missing_id_and_non_geometry_elements_are_rejected():
    with pytest.raises(ValueError, match="missing or duplicated"):
        edit_svg_element(SVG, "not-present", {"r": 4})
    text_svg = SVG.replace(
        '<circle id="point-a" cx="20" cy="30" r="3" fill="#112233"/>',
        '<text id="point-a">not geometry</text>',
    )
    with pytest.raises(ValueError, match="not visible editable tactile geometry"):
        edit_svg_element(text_svg, "point-a", {"r": 4})


def test_no_op_and_empty_changes_are_rejected():
    with pytest.raises(ValueError, match="at least one"):
        edit_svg_element(SVG, "point-a", {})
    with pytest.raises(ValueError, match="did not change"):
        edit_svg_element(SVG, "point-a", {"r": "3"})


def test_prepare_assigns_stable_ids_only_to_visible_geometry():
    source = """<svg xmlns="http://www.w3.org/2000/svg">
      <defs><circle cx="1" cy="1" r="1"/></defs>
      <circle cx="2" cy="2" r="2"/>
      <rect id="tactile-geometry-0002" x="1" y="1" width="2" height="2"/>
      <path d="M0 0L1 1"/>
    </svg>"""
    prepared = ensure_editable_ids(source)
    items = inspect_editable_elements(prepared)
    assert [item["id"] for item in items] == [
        "tactile-geometry-0001", "tactile-geometry-0002", "tactile-geometry-0003"
    ]
    assert prepared.count('id="tactile-geometry-0001"') == 1
    assert ensure_editable_ids(prepared) == prepared


def test_prepare_preserves_comments_and_existing_ids():
    prepared = ensure_editable_ids(
        '<svg xmlns="http://www.w3.org/2000/svg"><!-- keep -->'
        '<circle id="existing" cx="1" cy="1" r="1"/>'
        '<rect x="1" y="1" width="2" height="2"/></svg>'
    )
    assert "<!-- keep -->" in prepared
    assert 'id="existing"' in prepared
    assert 'id="tactile-geometry-0001"' in prepared


def test_shapes_in_definitions_are_not_editable():
    source = """<svg xmlns="http://www.w3.org/2000/svg">
      <defs><circle id="template" cx="1" cy="1" r="1"/></defs>
      <circle id="visible" cx="2" cy="2" r="2"/>
    </svg>"""
    assert [item["id"] for item in inspect_editable_elements(source)] == ["visible"]


def test_adding_style_and_transform_to_self_closing_shape_keeps_valid_xml():
    edited = edit_svg_element(
        SVG, "point-a",
        {"stroke": "#123456", "translate_x": 2, "translate_y": 3},
    )
    point = by_id(edited, "point-a")
    assert point.get("stroke") == "#123456"
    assert point.get("transform") == "translate(2.0000 3.0000) scale(1.000000 1.000000)"


def test_hidden_definition_shape_cannot_be_edited():
    source = """<svg xmlns="http://www.w3.org/2000/svg">
      <defs><circle id="template" cx="1" cy="1" r="1"/></defs>
    </svg>"""
    with pytest.raises(ValueError, match="not visible editable"):
        edit_svg_element(source, "template", {"r": 2})
