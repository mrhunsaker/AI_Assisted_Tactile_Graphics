from defusedxml import ElementTree as ET

from app.validator import validate_tactile_svg
from validate_tactile_svg import approx_bbox, extract_root_namespaces

INKSCAPE = "http://www.inkscape.org/namespaces/inkscape"
SODIPODI = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"


def test_invalid_xml_fails():
    report = validate_tactile_svg("<broken")
    assert report.valid is False
    assert report.issues[0].rule_id == "VR-01"


def test_print_text_is_rejected():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg"
      xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}">
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels">
        <text>ABC</text>
      </g>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(i.rule_id == "VR-03" and i.severity == "error" for i in report.issues)


def test_unicode_braille_is_recognized_and_namespaces_are_extracted():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg"
      xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}"/>'''
    assert extract_root_namespaces(svg) == {"inkscape": INKSCAPE, "sodipodi": SODIPODI}
    report = validate_tactile_svg(svg)
    assert not any("Missing or invalid xmlns" in issue.message for issue in report.issues)


def test_unicode_braille_pattern_is_allowed():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg"
      xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}">
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels">
        <text>⠁⠃⠉</text>
      </g>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert not any(i.rule_id == "VR-03" for i in report.issues)


def test_entity_expansion_is_rejected():
    svg = '<!DOCTYPE svg [<!ENTITY x "boom">]><svg>&x;</svg>'
    report = validate_tactile_svg(svg)
    assert report.valid is False



def test_path_and_point_list_geometry_have_bounding_boxes():
    path = ET.fromstring('<path d="M 2 3 C 2 13 12 13 12 3"/>')
    polyline = ET.fromstring('<polyline points="1,2 8,9 4,12"/>')
    polygon = ET.fromstring('<polygon points="-2,-1 3,4 6,0"/>')

    path_box = approx_bbox(path, "mm")
    assert path_box is not None
    assert path_box[0] <= 2 and path_box[1] <= 3
    assert path_box[2] >= 12 and path_box[3] >= 13
    assert approx_bbox(polyline, "mm") == (1, 2, 8, 12)
    assert approx_bbox(polygon, "mm") == (-2, -1, 6, 4)


def test_path_geometry_participates_in_label_clearance_validation():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg"
      xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm">
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes">
        <path id="near-label" d="M 8 0 L 8 20" stroke="black" stroke-width="1"/>
      </g>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels">
        <text id="braille-label" x="0" y="0">⠁</text>
      </g>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(
        issue.rule_id == "VR-05" and issue.element_id == "braille-label"
        and issue.details["against_element_id"] == "near-label"
        for issue in report.issues
    )


def test_invalid_path_data_is_not_assigned_a_false_bounding_box():
    path = ET.fromstring('<path d="M 0 nope"/>')
    assert approx_bbox(path, "mm") is None


def test_print_text_in_tspan_tail_is_rejected():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg"
      xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}">
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels">
        <text><tspan>⠁</tspan>PRINT TEXT</text>
      </g>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(i.rule_id == "VR-03" and i.severity == "error" for i in report.issues)


def test_print_text_in_nested_anchor_is_rejected():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg"
      xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}">
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels">
        <text><a href="#target">PRINT TEXT</a></text>
      </g>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(i.rule_id == "VR-03" and i.severity == "error" for i in report.issues)


def test_required_layers_and_duplicate_ids_are_reported():
    layers = "".join(
        f'<g id="layer-{index}" inkscape:groupmode="layer" inkscape:label="{label}"/>'
        for index, label in enumerate([
            "01_Page_Guides_NonPrinting", "02_Area_Textures",
            "03_Primary_Lines_And_Axes", "04_Lead_Lines",
            "05_Point_Symbols", "06_Key_Legend_Samples", "07_UEB_Braille_Labels",
        ])
    )
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}">{layers}<rect id="duplicate"/><circle id="duplicate"/></svg>'
    report = validate_tactile_svg(svg)
    assert any("Duplicate SVG element id" in issue.message for issue in report.issues)
    assert not any("Required editable layer is missing" in issue.message for issue in report.issues)


def test_missing_required_layer_is_reported():
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}"/>'
    report = validate_tactile_svg(svg)
    assert any("Required editable layer is missing" in issue.message for issue in report.issues)


def test_transformed_geometry_outside_physical_page_is_rejected():
    labels = "".join(
        f'<g id="layer-{index}" inkscape:groupmode="layer" inkscape:label="{label}"/>'
        for index, label in enumerate([
            "01_Page_Guides_NonPrinting", "02_Area_Textures",
            "03_Primary_Lines_And_Axes", "04_Lead_Lines",
            "05_Point_Symbols", "06_Key_Legend_Samples",
        ])
    )
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
      {labels}
      <g id="layer-labels" inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels">
        <g transform="translate(95 0)"><rect id="off-page" x="0" y="5" width="10" height="10"/></g>
      </g>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(issue.rule_id == "VR-09" and issue.element_id == "off-page" for issue in report.issues)

def test_transformed_geometry_bounds_are_checked_without_viewbox():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><g transform="translate(380 0)"><rect id="off-page-no-viewbox" width="10" height="10"/></g></g>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(issue.rule_id == "VR-09" and issue.element_id == "off-page-no-viewbox" for issue in report.issues)

def test_duplicate_layer_labels_are_rejected():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}">
      <g id="first" inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g id="second" inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any("Duplicate Inkscape layer label" in issue.message for issue in report.issues)

def test_label_clearance_uses_nested_transformed_obstacle_geometry():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><g transform="translate(-10 0)"><rect id="moved-obstacle" x="15" y="5" width="10" height="10"/></g></g>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><text id="transformed-label" x="0" y="10">⠁</text></g>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(
        issue.rule_id == "VR-05" and issue.element_id == "transformed-label"
        and issue.details["against_element_id"] == "moved-obstacle"
        for issue in report.issues
    )

def test_physical_page_dimensions_are_required_for_bounds_validation():
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}"/>'
    report = validate_tactile_svg(svg)
    assert any(issue.rule_id == "VR-09" and "positive physical width and height" in issue.message for issue in report.issues)


def test_malformed_viewbox_is_reported_without_crashing():
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 nope 100 100"/>'
    report = validate_tactile_svg(svg)
    assert any(issue.rule_id == "VR-09" and "viewBox is malformed" in issue.message for issue in report.issues)

def test_nested_texture_styles_count_toward_component_variety_cap():
    fills = "".join(f'<rect id="nested-{i}" width="20" height="20" fill="{fill}"/>' for i, fill in enumerate(
        ["#111111", "#222222", "#333333", "#444444", "#555555", "#666666"]
    ))
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><g>{fills}</g></g>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(issue.rule_id == "VR-06" and "Too many area textures" in issue.message for issue in report.issues)

def test_arc_path_geometry_participates_in_page_bounds():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><path id="arc-off-page" d="M 10 10 A 20 20 0 0 1 80 80"/></g>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(issue.rule_id == "VR-09" and issue.element_id == "arc-off-page" for issue in report.issues)

def test_ellipse_geometry_has_a_physical_bounding_box():
    ellipse = ET.fromstring('<ellipse cx="10" cy="12" rx="4" ry="6"/>')
    assert approx_bbox(ellipse, "mm") == (6, 6, 14, 18)

def test_preserve_aspect_ratio_none_uses_independent_page_scales():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 50" preserveAspectRatio="none">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><rect id="negative-y" x="10" y="-10" width="10" height="10"/></g>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(issue.rule_id == "VR-09" and issue.element_id == "negative-y" for issue in report.issues)


def test_unsupported_preserve_aspect_ratio_is_reported():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 50" preserveAspectRatio="bogus">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(issue.rule_id == "VR-09" and "preserveAspectRatio" in issue.message for issue in report.issues)

def test_viewbox_coordinates_are_independent_of_physical_page_units():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="4in" height="4in" viewBox="0 0 1000 1000">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><rect id="inside-page" x="400" y="400" width="100" height="100"/></g>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert not any(issue.rule_id == "VR-09" and issue.element_id == "inside-page" for issue in report.issues)


def test_no_viewbox_unitless_geometry_uses_css_pixels():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><rect id="css-pixel-geometry" x="200" y="10" width="10" height="10"/></g>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert not any(issue.rule_id == "VR-09" and issue.element_id == "css-pixel-geometry" for issue in report.issues)

def test_invalid_path_tokens_are_reported_as_unverifiable_page_geometry():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><path id="malformed-path" d="M 0 0 @ L 10 10"/></g>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(issue.rule_id == "VR-09" and issue.element_id == "malformed-path" for issue in report.issues)

def test_vector_braille_dots_are_checked_for_label_clearance():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><rect id="near-vector-braille" x="12" y="9" width="10" height="4"/></g>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><g id="vector-label" data-braille-text="a"><circle cx="10" cy="10" r="1"/></g></g>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(
        issue.rule_id == "VR-05"
        and issue.element_id == "vector-label"
        and issue.details["against_element_id"] == "near-vector-braille"
        for issue in report.issues
    )

def _svg_with_layers(content=""):
    names = [
        "01_Page_Guides_NonPrinting", "02_Area_Textures",
        "03_Primary_Lines_And_Axes", "04_Lead_Lines",
        "05_Point_Symbols", "06_Key_Legend_Samples",
        "07_UEB_Braille_Labels",
    ]
    layers = "".join(
        f'<g inkscape:groupmode="layer" inkscape:label="{name}">'
        f'{content if name == "02_Area_Textures" else ""}</g>'
        for name in names
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" '
        f'xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">'
        f'{layers}</svg>'
    )


def test_image_geometry_is_checked_against_physical_page_bounds():
    report = validate_tactile_svg(_svg_with_layers('<image id="off-page-image" x="90" y="10" width="20" height="20" href="#placeholder"/>'))
    assert any(issue.rule_id == "VR-09" and issue.element_id == "off-page-image" for issue in report.issues)


def test_use_geometry_fails_closed_when_referenced_bounds_are_not_resolved():
    report = validate_tactile_svg(_svg_with_layers('<use id="unresolved-use" href="#shape" x="90" y="10"/>'))
    assert any(issue.rule_id == "VR-09" and issue.element_id == "unresolved-use" and "<use>" in issue.message for issue in report.issues)


def test_unused_definition_geometry_is_not_treated_as_rendered_page_content():
    svg = _svg_with_layers().replace("</svg>", '<defs><rect id="unused-off-page" x="150" y="0" width="10" height="10"/></defs></svg>')
    report = validate_tactile_svg(svg)
    assert not any(issue.rule_id == "VR-09" and issue.element_id == "unused-off-page" for issue in report.issues)


def test_arc_path_with_invalid_flags_is_unverifiable():
    report = validate_tactile_svg(_svg_with_layers('<path id="bad-arc" d="M 1 1 A 10 10 0 2 0 50 50"/>'))
    assert any(issue.rule_id == "VR-09" and issue.element_id == "bad-arc" for issue in report.issues)


def test_path_must_begin_with_moveto():
    report = validate_tactile_svg(_svg_with_layers('<path id="bad-start" d="L 10 10"/>'))
    assert any(issue.rule_id == "VR-09" and issue.element_id == "bad-start" for issue in report.issues)

def test_outer_svg_transform_is_applied_after_viewbox_mapping_in_css_pixels():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100" transform="translate(3.7795 0)">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><rect id="at-right-edge" x="98" y="10" width="1" height="1"/></g>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert not any(issue.rule_id == "VR-09" and issue.element_id == "at-right-edge" for issue in report.issues)


def test_namespace_extraction_ignores_svg_markup_in_comments_and_quoted_gt():
    xml = (
        '<!-- Example: <svg xmlns:inkscape="wrong" xmlns:sodipodi="wrong"/> -->'
        f'<svg xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" '
        'aria-label="input > output"/>'
    )
    assert extract_root_namespaces(xml) == {"inkscape": INKSCAPE, "sodipodi": SODIPODI}

def test_nonrendered_definitions_do_not_count_as_clearance_obstacles():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><defs><rect id="unused-near-label" x="12" y="9" width="10" height="4"/></defs></g>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><g id="vector-label" data-braille-text="a"><circle cx="10" cy="10" r="1"/></g></g>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert not any(issue.rule_id == "VR-05" and issue.details and issue.details.get("against_element_id") == "unused-near-label" for issue in report.issues)

def test_nested_svg_viewports_fail_closed_for_page_bounds():
    svg = _svg_with_layers('<svg id="nested-viewport" x="90" y="90" width="20" height="20" viewBox="0 0 10 10"><rect width="10" height="10"/></svg>')
    report = validate_tactile_svg(svg)
    assert any(issue.rule_id == "VR-09" and issue.element_id == "nested-viewport" and "Nested SVG viewports" in issue.message for issue in report.issues)

def test_image_percentage_coordinates_fail_closed():
    report = validate_tactile_svg(_svg_with_layers('<image id="percentage-image" x="50%" y="0" width="10" height="10" href="#placeholder"/>'))
    assert any(issue.rule_id == "VR-09" and issue.element_id == "percentage-image" for issue in report.issues)

def test_malformed_text_matrix_transform_is_reported_without_crashing():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><text id="bad-matrix" x="10" y="10" transform="matrix(a,0,0,1,0,0)">⠁</text></g>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert any(issue.rule_id == "VR-04" and issue.element_id == "bad-matrix" for issue in report.issues)
    assert any(issue.rule_id == "VR-09" and issue.element_id == "bad-matrix" for issue in report.issues)


def test_vr06_ignores_non_shape_fills_to_match_node_validator():
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg"
      xmlns:inkscape="{INKSCAPE}" xmlns:sodipodi="{SODIPODI}"
      width="100mm" height="100mm" viewBox="0 0 100 100">
      <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
      <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures">
        <g fill="#111111"><text fill="#222222">metadata fill</text></g>
        <g fill="#333333"><ellipse fill="#444444" cx="20" cy="20" rx="5" ry="5"/></g>
      </g>
      <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
      <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
      <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
      <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
      <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
    </svg>'''
    report = validate_tactile_svg(svg)
    assert not any(
        issue.rule_id == "VR-06" and "Too many area textures" in issue.message
        for issue in report.issues
    )


def test_output_profile_enforces_page_dimensions():
    svg = _svg_with_layers('<rect id="inside" x="20" y="20" width="10" height="10"/>')
    report = validate_tactile_svg(
        svg,
        output_config={"page_width_mm": 215.9, "page_height_mm": 279.4,
                       "page_margin_x_mm": 12.7, "page_margin_y_mm": 12.7},
    )
    assert any(issue.rule_id == "VR-10" and "dimensions" in issue.message for issue in report.issues)


def test_output_profile_enforces_content_margins():
    svg = _svg_with_layers('<rect id="too-close" x="1" y="20" width="10" height="10"/>')
    report = validate_tactile_svg(
        svg,
        output_config={"page_width_mm": 100, "page_height_mm": 100,
                       "page_margin_x_mm": 10, "page_margin_y_mm": 10},
    )
    assert any(issue.rule_id == "VR-10" and issue.element_id == "too-close" for issue in report.issues)


def test_output_profile_ignores_nonprinting_page_guides_for_margins():
    svg = _svg_with_layers('<rect id="guide" x="0" y="0" width="100" height="1"/>')
    # Move the rectangle into the first, explicitly nonprinting layer.
    svg = svg.replace('inkscape:label="02_Area_Textures"><rect', 'inkscape:label="02_Area_Textures"></g><g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"><rect')
    report = validate_tactile_svg(
        svg,
        output_config={"page_width_mm": 100, "page_height_mm": 100,
                       "page_margin_x_mm": 10, "page_margin_y_mm": 10},
    )
    assert not any(issue.rule_id == "VR-10" and issue.element_id == "guide" for issue in report.issues)
