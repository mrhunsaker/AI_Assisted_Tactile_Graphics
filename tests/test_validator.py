from app.validator import validate_tactile_svg

def test_rejects_non_svg_xml():
    report = validate_tactile_svg("<not-svg/>")
    assert not report.valid

def test_rejects_print_text():
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"><g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><text>ABC</text></g></svg>'''
    report = validate_tactile_svg(svg)
    assert any(issue.rule_id == "VR-03" for issue in report.issues)
