"""Preliminary structural checks; this is not a BANA certification engine."""
from dataclasses import asdict,dataclass
import re
from defusedxml import ElementTree as ET
INK="http://www.inkscape.org/namespaces/inkscape"; SOD="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
BRAILLE=re.compile(r"^[\u2800-\u283f\s]*$")
@dataclass
class Issue:
    rule_id:str; severity:str; message:str; element_id:str|None=None
@dataclass
class Report:
    valid:bool; error_count:int; warning_count:int; issues:list[Issue]
    def to_dict(self): return {"valid":self.valid,"error_count":self.error_count,"warning_count":self.warning_count,"issues":[asdict(i) for i in self.issues]}
def validate_tactile_svg(svg_text:str,svg_name="generated.svg",companion_text=None):
    issues=[]
    def add(r,s,m,e=None): issues.append(Issue(r,s,m,e.get("id") if e is not None else None))
    try: root=ET.fromstring(svg_text)
    except Exception as exc: add("VR-01","error",f"Malformed XML: {exc}"); return Report(False,1,0,issues)
    if root.tag.split("}")[-1]!="svg": add("VR-01","error","Root must be <svg>.")
    if f'xmlns:inkscape="{INK}"' not in svg_text: add("VR-01","error","Missing Inkscape namespace.")
    if f'xmlns:sodipodi="{SOD}"' not in svg_text: add("VR-01","error","Missing Sodipodi namespace.")
    layers={}
    for g in [e for e in list(root) if e.tag.split("}")[-1]=="g"]:
        label=g.get(f"{{{INK}}}label")
        if g.get(f"{{{INK}}}groupmode")!="layer": add("VR-02","error","Top-level group is not an Inkscape layer.",g)
        if not label: add("VR-02","error","Layer lacks Inkscape label.",g)
        else: layers[label]=g
    tokens=set()
    for e in root.iter():
        tag=e.tag.split("}")[-1]
        if tag=="textPath": add("VR-04","error","Text on path is forbidden.",e)
        if tag in {"text","tspan"}:
            t="".join(e.itertext())
            if t.strip() and not BRAILLE.fullmatch(t): add("VR-03","error","Non-Braille print text detected.",e)
            tokens.update(re.findall(r"[\u2800-\u283f]+",t))
            if re.search(r"rotate|skew",e.get("transform",""),re.I): add("VR-04","error","Braille text rotated/skewed.",e)
        if e.get(f"{{{SOD}}}insensitive")=="true": add("VR-02","error","Locked element detected.",e)
    layer=layers.get("07_UEB_Braille_Labels")
    if layer is not None and re.search(r"rotate|skew",layer.get("transform",""),re.I): add("VR-04","error","Braille layer rotated/skewed.",layer)
    if not tokens: add("VR-03","warning","No Unicode Braille labels found.")
    if tokens and companion_text is None: add("VR-08","warning","Companion document missing; key parity not checked.")
    errors=sum(i.severity=="error" for i in issues); warnings=sum(i.severity=="warning" for i in issues)
    return Report(errors==0,errors,warnings,issues)
