from app.validator import validate_tactile_svg

def test_invalid_xml_fails():
    assert validate_tactile_svg("<broken").valid is False

def test_print_text_is_rejected():
    svg='<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"><g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><text>ABC</text></g></svg>'
    report=validate_tactile_svg(svg)
    assert any(i.rule_id=="VR-03" and i.severity=="error" for i in report.issues)
