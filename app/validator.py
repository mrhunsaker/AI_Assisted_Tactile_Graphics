"""Conservative structural SVG checks; not a BANA certification engine."""
from dataclasses import asdict, dataclass
import re
from defusedxml import ElementTree as ET

INKSCAPE = "http://www.inkscape.org/namespaces/inkscape"
SODIPODI = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
BRAILLE = re.compile(r"^[\u2800-\u283f\s]*$")

@dataclass
class Issue:
    rule_id: str
    severity: str
    message: str
    element_id: str | None = None

@dataclass
class Report:
    valid: bool
    error_count: int
    warning_count: int
    issues: list[Issue]
    def to_dict(self):
        return {"valid": self.valid, "error_count": self.error_count,
                "warning_count": self.warning_count,
                "issues": [asdict(issue) for issue in self.issues]}

def validate_tactile_svg(svg_text: str, svg_name: str = "generated.svg",
                         companion_text: str | None = None) -> Report:
    issues: list[Issue] = []
    def add(rule, severity, message, elem=None):
        issues.append(Issue(rule, severity, message, elem.get("id") if elem is not None else None))
    try:
        root = ET.fromstring(svg_text)
    except Exception as exc:
        add("VR-01", "error", f"SVG is not well-formed XML: {exc}")
        return Report(False, 1, 0, issues)
    if root.tag.split("}")[-1] != "svg":
        add("VR-01", "error", "Document root must be <svg>.")
    if root.get("xmlns:inkscape") != INKSCAPE and not svg_text.startswith("\ufeff"):
        # ElementTree namespace declarations are not retained as attributes. Inspect source.
        if f'xmlns:inkscape="{INKSCAPE}"' not in svg_text:
            add("VR-01", "error", "Missing required Inkscape namespace declaration.")
    if f'xmlns:sodipodi="{SODIPODI}"' not in svg_text:
        add("VR-01", "error", "Missing required Sodipodi namespace declaration.")
    top_groups = [e for e in list(root) if e.tag.split("}")[-1] == "g"]
    layers = {}
    for group in top_groups:
        mode = group.get(f"{{{INKSCAPE}}}groupmode")
        label = group.get(f"{{{INKSCAPE}}}label")
        if mode != "layer":
            add("VR-02", "error", "Top-level group is not an Inkscape layer.", group)
        if not label:
            add("VR-02", "error", "Inkscape layer has no readable label.", group)
        else:
            layers[label] = group
        if group.get(f"{{{SODIPODI}}}insensitive") == "true":
            add("VR-02", "error", "Layer is locked.", group)
    tokens = set()
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag == "textPath":
            add("VR-04", "error", "Text on a path is not permitted.", elem)
        if tag in {"text", "tspan"}:
            text = "".join(elem.itertext())
            if text.strip() and not BRAILLE.fullmatch(text):
                add("VR-03", "error", "Text contains characters outside the allowed Unicode Braille range.", elem)
            tokens.update(re.findall(r"[\u2800-\u283f]+", text))
            transform = elem.get("transform", "")
            if re.search(r"rotate|skew", transform, re.I):
                add("VR-04", "error", "Braille text must not be rotated or skewed.", elem)
        if elem.get(f"{{{SODIPODI}}}insensitive") == "true":
            add("VR-02", "error", "Locked SVG element detected.", elem)
    label_layer = layers.get("07_UEB_Braille_Labels")
    if label_layer is not None and re.search(r"rotate|skew", label_layer.get("transform", ""), re.I):
        add("VR-04", "error", "Braille label layer is rotated or skewed.", label_layer)
    # Geometry rules needing robust rendered bounding boxes are warnings, not false precision.
    for elem in root.iter():
        if elem.tag.split("}")[-1] in {"path", "rect", "circle", "line", "polygon", "polyline"}:
            if elem.get("stroke-width") is None and elem.get("stroke") not in (None, "none"):
                add("VR-07", "warning", "Stroke width is implicit; verify after rendering.", elem)
    if not tokens:
        add("VR-08", "warning", "No Unicode Braille label tokens were found.")
    elif companion_text is None:
        add("VR-08", "warning", "Companion embossing document was not supplied; abbreviation parity was not checked.")
    errors = sum(i.severity == "error" for i in issues)
    warnings = sum(i.severity == "warning" for i in issues)
    return Report(errors == 0, errors, warnings, issues)
