from app.validator import validate_tactile_svg
from validate_tactile_svg import extract_root_namespaces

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
