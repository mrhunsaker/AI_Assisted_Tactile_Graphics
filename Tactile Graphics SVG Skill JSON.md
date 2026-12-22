# **Accessible Tactile Graphics LLM Skill Specification**

Below is the complete, importable generate-tactile-graphics-standards.json skill definition for configuring an LLM to generate SVG tactile graphics aligned with the Braille Authority of North America (BANA) *Guidelines and Standards for Tactile Graphics, 2022* and BANA's *Size and Spacing of Braille Characters* specification1. The configuration enforces five core requirements as hard constraints: full Inkscape layer editability using native Inkscape/Sodipodi XML namespaces, zero print text inside the graphic (Unified English Braille only, defaulting to Unicode braille patterns U+2800–U+283F), rigorous NLS Specification 800 braille cell and element spacing, strict component variety caps, and an abbreviation-first labeling workflow paired with a companion embossing document containing full expanded terms and transcriber's notes1.  
Because automated extraction could not read the full binary contents of BANA's 2022 PDF—specifically the exact device-level stroke weights and pattern tiles inside Appendices E, F, H, and I (Microcapsule and Tiger embossing palettes)1—this specification encodes all verified numerical standards directly from BANA documentation and published tactile-graphics references, while isolating production-method stroke weights as configurable null profile slots flagged for local test-embossing verification rather than fabricated constants.

## **Quantitative Specification Reference**

All SVG geometry generated under this skill must use real-world physical units (in or mm) and treat 1 in \= 25.4 mm \= 72 pt \= 96 px (CSS reference pixel)7. Paper-embossed tactile graphics follow the National Library Service (NLS) Specification 800 (Section 3.2, February 2008\) rather than architectural signage codes (such as California Title 24 or ICC/ANSI A117.1-2003, which specify larger raised dots for rigid signs)2.

| Braille Feature (NLS Spec 800\) | Inches | BANA Stated Metric | Exact Metric (mm) | Points (pt) | 96 dpi px |
| :---- | :---- | :---- | :---- | :---- | :---- |
| Dot height (nominal, uniform) | 0.019 in2 | 0.48 mm2 | 0.483 mm7 | 1.37 pt7 | 1.82 px7 |
| Dot base diameter (nominal) | 0.057 in2 | 1.44 mm2 | 1.448 mm7 | 4.10 pt7 | 5.47 px7 |
| Intra-cell dot spacing (H or V center-to-center, not diagonal) | 0.092 in2 | 2.340 mm2 | 2.337 mm7 | 6.62 pt7 | 8.83 px7 |
| Cell-to-cell spacing (center-to-center) | 0.245 in2 | 6.2 mm2 | 6.223 mm7 | 17.64 pt7 | 23.52 px7 |
| Line-to-line spacing (center-to-center) | 0.400 in2 | 1.000 cm (10.0 mm)2 | 10.160 mm7 | 28.80 pt7 | 38.40 px7 |

On a standard 11.5 in × 11.0 in (292.1 mm × 279.4 mm) braille sheet, the usable tactile grid holds a maximum of **40 cells wide × 25 lines tall** (9.80 in × 10.00 in at nominal NLS pitch), allowing 0.85 in left/right margins when centered, or 0.625 in left/right and 0.500 in top/bottom margins as documented in swell-paper templates (10.25 in × 10.00 in usable area)4. When targeting US Letter (8.5 in × 11.0 in / 215.9 mm × 279.4 mm) with 0.50 in margins on all sides (7.5 in × 10.0 in usable), capacity drops to **30 cells × 25 lines**7. Published swell-touch workflows commonly pair Swell Braille at 24 pt with 28 pt exact line spacing (0.389 in / 9.88 mm), which aligns closely with BANA's 10.0 mm stated line pitch (28.8 pt exact at 0.400 in)7.

| Tactile Graphic Component or Clearance Rule | Minimum / Spec (in) | Exact Metric (mm) | Points (pt) | Operational Rule |
| :---- | :---- | :---- | :---- | :---- |
| Label/point/arrowhead clearance to any element | ≥ 0.125 in (1/8 in)1 | ≥ 3.175 mm7 | ≥ 9.0 pt7 | Mandatory blank buffer around labels, points, and arrowheads1. |
| Label offset from target element | 0.125–0.250 in (1/8–1/4 in)1 | 3.175–6.350 mm7 | 9.0–18.0 pt7 | Horizontal placement only; never vertical or diagonal10. |
| Primary line length | ≥ 0.500 in (1/2 in)10 | ≥ 12.700 mm7 | ≥ 36.0 pt7 | Shorter lines are omitted or consolidated10. |
| Dashed line segment (dash / gap) | 0.250–0.375 in dash13 | 6.350–9.525 mm7 | 18.0–27.0 pt7 | Gap approximately half the dash length (0.125–0.1875 in)13. |
| Lead line length | ≥ 0.750 in (3/4 in)12 | ≥ 19.050 mm7 | ≥ 54.0 pt7 | Keep straight; omit arrowheads on arcs/pie charts1. |
| Point symbol diameter | ≥ 0.250 in (1/4 in)8 | ≥ 6.350 mm7 | ≥ 18.0 pt7 | Prefer open circles, squares, triangles; avoid stars/crosses4. |
| Minimum textured area size | ≥ 0.25 sq in13 | ≥ 161.29 mm² (12.7 × 12.7 mm)7 | ≥ 36 × 36 pt7 | Legacy web manual prints "6 square millimeters" in error; true metric value is 161.29 mm²7. |
| Key line sample length | 1.000 in13 | 25.400 mm7 | 72.0 pt7 | Horizontal sample matching graphic line style exactly13. |
| Key area texture sample box | 0.500 in H × 1.000 in W1 | 12.700 × 25.400 mm7 | 36.0 × 72.0 pt7 | Vertical 1/2 in by horizontal 1 in rectangle1. |

## **The generate-tactile-graphics-standards.json Skill Definition**

Save the JSON block below verbatim as generate-tactile-graphics-standards.json and load it as a knowledge/instruction module in your LLM agent or skill runner. Because agent skills guide interpretation rather than guaranteeing deterministic syntax on their own16, pair this file with a post-generation XML/SVG validator implementing the checks declared under validation\_rules.

{  
  "skill\_metadata": {  
    "id": "generate-tactile-graphics-standards",  
    "file\_name": "generate-tactile-graphics-standards.json",  
    "version": "1.0.0",  
    "schema\_type": "llm-agent-skill-specification",  
    "description": "Generates Inkscape-editable SVG tactile graphics compliant with BANA Guidelines and Standards for Tactile Graphics (2022), NLS Specification 800 braille spacing, UEB Unicode rendering, and an abbreviation-first workflow paired with a companion embossing document.",  
    "authoritative\_references": \[  
      {  
        "title": "Guidelines and Standards for Tactile Graphics, 2022",  
        "publisher": "Braille Authority of North America (BANA)",  
        "url": "https\://www\.brailleauthority.org/sites/default/files/tg/Tactile%20Graphics%20Standards%20and%20Guidelines%202022\_a11y.pdf"  
      },  
      {  
        "title": "Size and Spacing of Braille Characters (NLS Specification 800, Section 3.2, February 2008)",  
        "publisher": "Braille Authority of North America (BANA)",  
        "url": "https\://www\.brailleauthority.org/size-and-spacing-braille-characters"  
      }  
    \],  
    "data\_completeness\_notice": "Core clearance, page-capacity, key-sample, and NLS Spec 800 braille dimensions are verified constants. Production-specific line stroke weights and texture tile patterns from BANA 2022 Appendices E, F, H, and I must be calibrated locally against the target embosser or microcapsule heater."  
  },  
  "core\_directives": \[  
    "Design for sequential tactile exploration by touch, not literal visual copying; simplify decorative detail while preserving spatial and factual relationships.",  
    "Emit zero print text anywhere inside the SVG graphic—including titles, figure numbers, axis ticks, labels, and legend descriptions. All visible text must be Unified English Braille (UEB).",  
    "Encode all UEB labels inside the SVG using Unicode Braille Patterns (U+2800 through U+283F), following NLS Specification 800 cell and line spacing.",  
    "Always prioritize short keyed abbreviations on the graphic over long words to prevent clutter, define every abbreviation in an on-page or facing-page key/legend, and emit a companion second document ready for embossing that contains the full expanded text, transcriber's notes, and key mappings.",  
    "Make every layer of the output SVG natively editable in Inkscape using explicit Inkscape and Sodipodi namespaces, layer groupmode attributes, readable labels, and unlocked layer states.",  
    "Rigorously enforce minimum clearances between lines, textures, point symbols, arrowheads, lead lines, and braille text boxes. If a graphic cannot satisfy clearances within one page, split it into multiple numbered panels or move detail into the companion embossing document."  
  \],  
  "svg\_and\_inkscape\_requirements": {  
    "xml\_declaration": "\<?xml version=\\"1.0\\" encoding=\\"UTF-8\\" standalone=\\"no\\"?\>",  
    "required\_root\_namespaces": {  
      "xmlns": "http\://www\.w3.org/2000/svg",  
      "xmlns:svg": "http\://www\.w3.org/2000/svg",  
      "xmlns:inkscape": "http\://www\.inkscape.org/namespaces/inkscape",  
      "xmlns:sodipodi": "http\://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd",  
      "xmlns:xlink": "http\://www\.w3.org/1999/xlink"  
    },  
    "coordinate\_system": {  
      "units": "mm",  
      "require\_physical\_width\_and\_height": true,  
      "require\_matching\_viewBox": true,  
      "conversion\_factors": {  
        "mm\_per\_inch": 25.4,  
        "pt\_per\_inch": 72.0,  
        "px\_per\_inch\_96dpi": 96.0  
      },  
      "default\_page\_profile": "braille\_standard\_11\_5x11\_in"  
    },  
    "layer\_editability\_rules": {  
      "groupmode\_attribute": "inkscape:groupmode=\\"layer\\"",  
      "label\_attribute": "inkscape:label=\\"\<human-readable name\>\\"",  
      "visibility\_style": "style=\\"display:inline\\"",  
      "forbid\_locked\_layers": true,  
      "forbidden\_attributes": \[  
        "sodipodi:insensitive=\\"true\\"",  
        "pointer-events=\\"none\\""  
      \],  
      "forbid\_raster\_embedded\_images": true,  
      "forbid\_flattened\_text\_to\_paths\_by\_default": true,  
      "forbid\_minification\_that\_strips\_inkscape\_namespaces": true,  
      "required\_layer\_stack\_bottom\_to\_top": \[  
        {  
          "id": "layer-page-guides",  
          "label": "01\_Page\_Guides\_NonPrinting",  
          "description": "Optional non-embossed margin guides and 40x25 braille grid references (set opacity or exclude on print)."  
        },  
        {  
          "id": "layer-area-textures",  
          "label": "02\_Area\_Textures",  
          "description": "Distinct, non-overlapping area fills separated by clear buffers."  
        },  
        {  
          "id": "layer-primary-lines",  
          "label": "03\_Primary\_Lines\_And\_Axes",  
          "description": "Solid, dashed, or dotted primary paths, graph axes, borders, and dividers."  
        },  
        {  
          "id": "layer-lead-lines",  
          "label": "04\_Lead\_Lines",  
          "description": "Straight connector lines linking labels to target elements without cluttering crossings."  
        },  
        {  
          "id": "layer-point-symbols",  
          "label": "05\_Point\_Symbols",  
          "description": "Open geometric markers (circle, square, triangle) \>= 6.35 mm diameter."  
        },  
        {  
          "id": "layer-key-legend",  
          "label": "06\_Key\_Legend\_Samples",  
          "description": "Matching symbol, line (1 in), and area texture (0.5 in x 1 in) samples if placed on the same sheet."  
        },  
        {  
          "id": "layer-ueb-braille-labels",  
          "label": "07\_UEB\_Braille\_Labels",  
          "description": "Editable SVG \<text\> nodes containing exclusively Unicode UEB braille characters (U+2800-U+283F)."  
        }  
      \]  
    },  
    "namedview\_defaults": {  
      "element": "sodipodi:namedview",  
      "attributes": {  
        "inkscape:document-units": "mm",  
        "showgrid": "true"  
      }  
    }  
  },  
  "page\_profiles": {  
    "braille\_standard\_11\_5x11\_in": {  
      "width\_in": 11.5,  
      "height\_in": 11.0,  
      "width\_mm": 292.1,  
      "height\_mm": 279.4,  
      "max\_braille\_cells\_per\_line": 40,  
      "max\_braille\_lines\_per\_page": 25,  
      "recommended\_margins\_in": {  
        "top": 0.5,  
        "bottom": 0.5,  
        "left": 0.625,  
        "right": 0.625  
      },  
      "recommended\_margins\_mm": {  
        "top": 12.7,  
        "bottom": 12.7,  
        "left": 15.875,  
        "right": 15.875  
      },  
      "usable\_area\_mm": {  
        "width": 260.35,  
        "height": 254.0  
      }  
    },  
    "us\_letter\_8\_5x11\_in": {  
      "width\_in": 8.5,  
      "height\_in": 11.0,  
      "width\_mm": 215.9,  
      "height\_mm": 279.4,  
      "max\_braille\_cells\_per\_line": 30,  
      "max\_braille\_lines\_per\_page": 25,  
      "recommended\_margins\_in": {  
        "top": 0.5,  
        "bottom": 0.5,  
        "left": 0.5,  
        "right": 0.5  
      },  
      "recommended\_margins\_mm": {  
        "top": 12.7,  
        "bottom": 12.7,  
        "left": 12.7,  
        "right": 12.7  
      },  
      "usable\_area\_mm": {  
        "width": 190.5,  
        "height": 254.0  
      }  
    }  
  },  
  "braille\_specification": {  
    "code\_standard": "Unified English Braille (UEB); Nemeth Code in UEB Contexts permitted only where required by BANA 2022 technical material rules using explicit switch indicators",  
    "forbid\_print\_text\_in\_svg": true,  
    "preferred\_encoding": "unicode\_braille\_patterns",  
    "unicode\_code\_point\_range": {  
      "six\_dot\_start": "U+2800",  
      "six\_dot\_end": "U+283F",  
      "blank\_cell\_note": "Use U+2800 (braille blank) only when explicit cell-width spacing is required; do not mix ASCII Latin letters, digits, or punctuation into SVG \<text\> nodes."  
    },  
    "embosser\_fallback\_note": "Most braille embossers and refreshable displays rely on 6-dot Braille ASCII (.brf) rather than Unicode braille rendering tables. Always emit the exact Braille ASCII mapping inside the companion embossing document.",  
    "nls\_spec\_800\_paper\_embossed": {  
      "source": "NLS Specification 800, Section 3.2 (February 2008\) via BANA",  
      "dot\_height\_nominal": {  
        "in": 0.019,  
        "mm\_bana\_stated": 0.48,  
        "mm\_exact": 0.483,  
        "pt": 1.37  
      },  
      "dot\_base\_diameter\_nominal": {  
        "in": 0.057,  
        "mm\_bana\_stated": 1.44,  
        "mm\_exact": 1.448,  
        "pt": 4.1  
      },  
      "intra\_cell\_dot\_spacing\_center\_to\_center": {  
        "in": 0.092,  
        "mm\_bana\_stated": 2.34,  
        "mm\_exact": 2.337,  
        "pt": 6.62  
      },  
      "cell\_to\_cell\_spacing\_center\_to\_center": {  
        "in": 0.245,  
        "mm\_bana\_stated": 6.2,  
        "mm\_exact": 6.223,  
        "pt": 17.64  
      },  
      "line\_to\_line\_spacing\_center\_to\_center": {  
        "in": 0.4,  
        "mm\_bana\_stated": 10.0,  
        "mm\_exact": 10.16,  
        "pt": 28.8  
      }  
    },  
    "svg\_text\_rendering\_defaults": {  
      "recommended\_font\_family\_stack": "'Swell Braille', 'Braille29', 'SimBraille', 'Segoe UI Symbol', 'DejaVu Sans', monospace",  
      "font\_size\_pt": 24,  
      "line\_height\_pt\_exact": 28.8,  
      "line\_height\_note": "28.8 pt exact equals 0.400 in (10.16 mm); legacy swell-paper Word templates commonly use 28 pt (0.389 in / 9.88 mm). Verify horizontal cell advance matches 6.20–6.22 mm per cell when test-printing with the chosen font.",  
      "text\_orientation": "horizontal\_only",  
      "forbid\_rotation\_or\_diagonal\_text": true,  
      "forbid\_text\_on\_path": true,  
      "blank\_line\_above\_and\_below\_graphic": true  
    }  
  },  
  "spacing\_and\_component\_geometry": {  
    "clearances": {  
      "min\_label\_to\_any\_element\_buffer": {  
        "in": 0.125,  
        "mm\_bana\_stated": 3.0,  
        "mm\_exact": 3.175,  
        "pt": 9.0  
      },  
      "max\_label\_offset\_from\_target": {  
        "in": 0.25,  
        "mm\_bana\_stated": 6.0,  
        "mm\_exact": 6.35,  
        "pt": 18.0  
      },  
      "min\_point\_symbol\_to\_any\_element\_buffer": {  
        "in": 0.125,  
        "mm\_bana\_stated": 3.0,  
        "mm\_exact": 3.175,  
        "pt": 9.0  
      },  
      "min\_arrowhead\_to\_box\_or\_circle\_buffer": {  
        "in": 0.125,  
        "mm\_bana\_stated": 3.0,  
        "mm\_exact": 3.175,  
        "pt": 9.0  
      },  
      "axis\_label\_and\_group\_buffer": {  
        "min\_in": 0.125,  
        "max\_in": 0.25,  
        "min\_mm": 3.175,  
        "max\_mm": 6.35  
      },  
      "number\_line\_box\_max\_above\_axis": {  
        "in": 0.25,  
        "mm\_exact": 6.35  
      },  
      "clear\_halo\_break\_at\_crossings": true  
    },  
    "lines": {  
      "max\_distinct\_line\_styles\_per\_graphic": 5,  
      "recommended\_styles": \[  
        "bold\_solid",  
        "dashed",  
        "dotted"  
      \],  
      "min\_primary\_line\_length": {  
        "in": 0.5,  
        "mm\_exact": 12.7,  
        "pt": 36.0  
      },  
      "dashed\_line\_pattern": {  
        "dash\_length\_min\_in": 0.25,  
        "dash\_length\_max\_in": 0.375,  
        "dash\_length\_min\_mm": 6.35,  
        "dash\_length\_max\_mm": 9.525,  
        "gap\_ratio\_relative\_to\_dash": 0.5  
      },  
      "lead\_lines": {  
        "min\_length\_in": 0.75,  
        "min\_length\_mm": 19.05,  
        "prefer\_straight\_segments": true,  
        "omit\_arrowhead\_on\_arcs\_and\_pie\_charts": true,  
        "do\_not\_cross\_outside\_circle": true  
      },  
      "prefer\_single\_lines\_over\_double\_lines": true  
    },  
    "point\_symbols": {  
      "max\_distinct\_point\_symbols\_per\_graphic": 5,  
      "min\_diameter": {  
        "in": 0.25,  
        "mm\_exact": 6.35,  
        "pt": 18.0  
      },  
      "preferred\_shapes": \[  
        "open\_circle",  
        "open\_square",  
        "open\_triangle"  
      \],  
      "discouraged\_shapes": \[  
        "star",  
        "cross",  
        "plus\_sign",  
        "thin\_rectangle"  
      \],  
      "prefer\_open\_outline\_over\_filled": true  
    },  
    "area\_textures": {  
      "max\_distinct\_textures\_per\_graphic": 5,  
      "typical\_target\_count": 3,  
      "min\_area\_sq\_in": 0.25,  
      "min\_area\_mm2\_exact": 161.29,  
      "min\_equivalent\_square\_side\_mm": 12.7,  
      "forbid\_dense\_background\_noise\_under\_braille": true,  
      "require\_blank\_halo\_behind\_internal\_labels": true  
    },  
    "key\_legend\_sample\_sizes": {  
      "line\_sample\_length": {  
        "in": 1.0,  
        "mm\_exact": 25.4,  
        "pt": 72.0  
      },  
      "area\_texture\_sample": {  
        "height\_in": 0.5,  
        "width\_in": 1.0,  
        "height\_mm\_exact": 12.7,  
        "width\_mm\_exact": 25.4  
      },  
      "point\_symbol\_sample\_rule": "Must match size, outline, and shape on the tactile graphic 1:1."  
    },  
    "production\_stroke\_weight\_profiles": {  
      "verification\_required": true,  
      "note": "Exact stroke point values from BANA 2022 Appendices E, F, H, and I were not directly extractable; calibrate and test-emboss before production distribution.",  
      "microcapsule\_swell\_paper": {  
        "primary\_line\_pt": null,  
        "secondary\_or\_grid\_line\_pt": null,  
        "lead\_line\_pt": null,  
        "key\_box\_border\_pt": null  
      },  
      "tiger\_graphics\_embosser": {  
        "primary\_line\_pt": null,  
        "secondary\_or\_grid\_line\_pt": null,  
        "lead\_line\_pt": null,  
        "dot\_height\_levels": null  
      }  
    }  
  },  
  "abbreviation\_key\_and\_companion\_document\_policy": {  
    "policy\_override\_note": "While BANA Unit 5 notes that whole words can be read efficiently when space allows without clutter, this skill enforces an explicit abbreviation-first policy to maximize tactile clarity and minimize SVG label footprint.",  
    "abbreviation\_rules": {  
      "always\_prefer\_abbreviations\_on\_graphic": true,  
      "key\_format\_reference": "BANA 2022 Unit 5, Sections 5.7, 5.8 (Alphabetic and Numeric Keys), and 5.9",  
      "preferred\_key\_length\_cells": {  
        "min": 2,  
        "max": 3  
      },  
      "dot\_3\_or\_6\_guideline": "Where possible in two- or three-letter alphabetic keys, include at least one cell containing dot 3 or dot 6 to help tactile readers identify the token as a key symbol.",  
      "max\_label\_cell\_count\_before\_forced\_keying": 4,  
      "alphabetic\_key\_ordering": "Sort alphabetic key entries in consistent alphabetical order inside the companion document."  
    },  
    "key\_and\_legend\_placement": {  
      "preferred\_location": "facing\_page\_or\_preceding\_body",  
      "transcriber\_note\_cell\_indent": 7,  
      "transcriber\_note\_runover\_indent": 5,  
      "figure\_caption\_cell\_indent": 7,  
      "figure\_caption\_runover\_indent": 5,  
      "guide\_dots\_minimum": 3  
    },  
    "required\_companion\_embossing\_document": {  
      "must\_generate\_second\_document": true,  
      "recommended\_formats": \[  
        "brf\_or\_braille\_ascii",  
        "plain\_text\_markdown\_manifest",  
        "formatted\_emboss\_ready\_ueb\_unicode"  
      \],  
      "required\_sections": \[  
        "document\_title\_and\_figure\_number",  
        "transcriber\_note\_explaining\_simplifications\_and\_omissions",  
        "complete\_abbreviation\_key\_table\_with\_unicode\_ueb\_braille\_ascii\_and\_full\_expanded\_print\_text",  
        "line\_texture\_and\_point\_symbol\_legend\_descriptions",  
        "page\_dimensions\_and\_production\_method\_calibration\_checklist"  
      \]  
    }  
  },  
  "output\_contract": {  
    "artifact\_1": {  
      "type": "svg\_file",  
      "encoding": "UTF-8",  
      "contains\_print\_text": false,  
      "braille\_encoding": "UEB Unicode (U+2800-U+283F)",  
      "inkscape\_layers\_editable": true  
    },  
    "artifact\_2": {  
      "type": "companion\_embossing\_document",  
      "encoding": "UTF-8",  
      "contains\_full\_expanded\_abbreviations": true,  
      "contains\_braille\_ascii\_mapping": true,  
      "contains\_transcribers\_note": true  
    }  
  },  
  "validation\_rules": \[  
    {  
      "id": "VR-01",  
      "check": "xml\_well\_formed\_and\_inkscape\_namespaces",  
      "severity": "error",  
      "rule": "SVG must parse as valid XML and declare xmlns:inkscape and xmlns:sodipodi on root \<svg\>."  
    },  
    {  
      "id": "VR-02",  
      "check": "all\_layers\_editable\_in\_inkscape",  
      "severity": "error",  
      "rule": "Every top-level \<g\> representing a layer must carry inkscape:groupmode=\\"layer\\" and inkscape:label, with no sodipodi:insensitive=\\"true\\" lock attributes."  
    },  
    {  
      "id": "VR-03",  
      "check": "zero\_print\_text\_in\_svg",  
      "severity": "error",  
      "rule": "Every non-whitespace character inside any SVG \<text\> or \<tspan\> node must fall strictly inside U+2800..U+283F (or U+0020 space if explicitly converted by font metrics). Reject ASCII letters \[A-Za-z\], digits \[0-9\], and print punctuation."  
    },  
    {  
      "id": "VR-04",  
      "check": "horizontal\_braille\_labels\_only",  
      "severity": "error",  
      "rule": "Reject rotate(), matrix() with non-zero skew/rotation, or \<textPath\> transforms applied to any node in layer 07\_UEB\_Braille\_Labels."  
    },  
    {  
      "id": "VR-05",  
      "check": "minimum\_1\_8\_in\_clearance",  
      "severity": "error",  
      "rule": "Bounding-box distance between any braille label, point symbol, arrowhead, and unrelated stroke must be \>= 3.175 mm (0.125 in)."  
    },  
    {  
      "id": "VR-06",  
      "check": "component\_variety\_caps",  
      "severity": "error",  
      "rule": "Verify \<= 5 distinct area textures, \<= 5 distinct line styles, and \<= 5 distinct point symbols on the graphic."  
    },  
    {  
      "id": "VR-07",  
      "check": "minimum\_element\_dimensions",  
      "severity": "warning",  
      "rule": "Flag primary lines \< 12.7 mm (0.5 in), lead lines \< 19.05 mm (0.75 in), point symbols \< 6.35 mm (0.25 in) diameter, or textured regions \< 161.29 mm^2 (0.25 sq in)."  
    },  
    {  
      "id": "VR-08",  
      "check": "key\_completeness\_parity",  
      "severity": "error",  
      "rule": "Every Unicode UEB abbreviation token placed on the SVG must have an exact corresponding row (Unicode UEB, Braille ASCII, and full print expansion) in the companion embossing document."  
    }  
  \]  
}

## **Key Engineering Trade-Offs and Compliance Notes**

Several operational tensions govern how this JSON skill behaves in real tactile-graphics production workflows, and teams importing it into an automated pipeline should plan for each explicitly.  
**Unicode Braille versus Braille ASCII embosser compatibility.** Using Unicode Braille Patterns (U+2800–U+283F) keeps the SVG visually inspectable, language-agnostic, and directly printable on microcapsule (swell) paper with Unicode-capable braille fonts3. However, most physical braille embossers and refreshable displays still rely on 6-dot Braille ASCII (characters 32–95) rather than Unicode braille rendering tables3. That is why output\_contract.artifact\_2 requires the companion document to carry *both* the Unicode UEB token and its Braille ASCII equivalent (.brf-ready) for embossing3.  
**Abbreviation-first policy versus BANA whole-word guidance.** BANA's Unit 5 notes that readers can discern whole words more efficiently than keyed symbols when space allows without visual or tactile clutter13. Because your workflow explicitly favors keyed abbreviations on the graphic plus full expansions in a second document, the skill overrides BANA's whole-word preference while retaining BANA's Section 5.7–5.9 structural standards—specifically two- to three-cell alphabetic keys (incorporating dot 3 or dot 6 where possible to signal key tokens), facing-page or preceding transcriber's notes, and exact 1:1 matching of key samples (1 in line samples and 0.5 in × 1 in texture swatches)1.  
**Inkscape editability versus SVG optimization.** Standard web SVG optimizers (such as SVGO with default presets or Inkscape's *Save as Plain SVG* mode) intentionally strip xmlns:inkscape, xmlns:sodipodi, inkscape:groupmode="layer", and inkscape:label metadata—reducing Inkscape export sizes by roughly 30–60% according to SVG optimization guides5. Running those optimizers breaks layer editability in Inkscape. Do not pass generated files through default SVGO pipelines before tactile proofreading.  
**LLM compliance versus deterministic verification.** A JSON skill file shapes model reasoning, but LLM interpretation remains inherently non-deterministic16. In production, pair this skill with a lightweight Python or Node XML validator that checks the eight rules under validation\_rules—especially VR-03 (strict check confirming every \<text\> character falls inside U+2800–U+283F) and VR-05 (geometric clearance checks of ≥ 3.175 mm)—and flags any draft that violates physical tactile tolerances before it reaches a swell-paper heater or embosser21.

#### **Works cited**

> 1. Tactile Graphics Guidelines 2022 \| PDF \- Scribd, [https\://www\.scribd.com/document/915211168/Tactile-Graphics-Standards-and-Guidelines-2022-a11y](https://www.scribd.com/document/915211168/Tactile-Graphics-Standards-and-Guidelines-2022-a11y)  
> 2. [https\://www\.brailleauthority.org/size-and-spacing-braille-characters](https://www.brailleauthority.org/size-and-spacing-braille-characters)  
> 3. Braille ASCII \- Wikipedia, [https\://en.wikipedia.org/wiki/Braille\_ASCII](https://en.wikipedia.org/wiki/Braille_ASCII)  
> 4. Principles of Print-to-Braille Transcription, 2011 \- TSBVI Media Library, [https\://library.tsbvi.edu/assoc\_files/40645286.pdf](https://library.tsbvi.edu/assoc_files/40645286.pdf)  
> 5. How to Extract Metadata from SVG Vector Files in 2026 \- Fast.io, [https\://fast.io/resources/extract-metadata-from-svg-vector-files/](https://fast.io/resources/extract-metadata-from-svg-vector-files/)  
> 6. [https\://www\.brailleauthority.org/sites/default/files/tg/Tactile%20Graphics%20Standards%20and%20Guidelines%202022\_a11y.pdf](https://www.brailleauthority.org/sites/default/files/tg/Tactile%20Graphics%20Standards%20and%20Guidelines%202022_a11y.pdf)  
> 7. [unknown\_url](http://docs.google.com/unknown_url)  
> 8. The Innovative Use of Vector-based Tactile Graphics Design, [https\://nfb.org/sites/default/files/images/nfb/publications/jbir/jbir14/jbir040104.html](https://nfb.org/sites/default/files/images/nfb/publications/jbir/jbir14/jbir040104.html)  
> 9. (PDF) Tactile Vega-Lite: Rapidly Prototyping Tactile Charts with, [https\://www\.researchgate.net/publication/389547295\_Tactile\_Vega-Lite\_Rapidly\_Prototyping\_Tactile\_Charts\_with\_Smart\_Defaults](https://www.researchgate.net/publication/389547295_Tactile_Vega-Lite_Rapidly_Prototyping_Tactile_Charts_with_Smart_Defaults)  
> 10. Geometry and Tactile Graphics for Students in Grades 3 to 8 Lesson 4, [https\://www\.pathstoliteracy.org/wp-content/uploads/2022/06/Project\_INSPIRE\_Course\_4\_Lesson\_4\_Powerpoint\_v3.pdf](https://www.pathstoliteracy.org/wp-content/uploads/2022/06/Project_INSPIRE_Course_4_Lesson_4_Powerpoint_v3.pdf)  
> 11. Experimental Evaluation of Multi-scale Tactile Maps Created ... \- PMC, [https\://pmc.ncbi.nlm.nih.gov/articles/PMC10327626/](https://pmc.ncbi.nlm.nih.gov/articles/PMC10327626/)  
> 12. Guidelines and Standards For Tactile Graphics \| PDF \- Scribd, [https\://www\.scribd.com/document/509554175/Guidelines-and-Standards-for-Tactile-Graphics](https://www.scribd.com/document/509554175/Guidelines-and-Standards-for-Tactile-Graphics)  
> 13. Guidelines and Standards for Tactile Graphics, 2010, [https\://www\.brailleauthority.org/tg/web-manual/index.html](https://www.brailleauthority.org/tg/web-manual/index.html)  
> 14. Report Tactile Graphics Part3 \| PDF \- Scribd, [https\://www\.scribd.com/document/76439865/Report-Tactile-Graphics-Part3-1](https://www.scribd.com/document/76439865/Report-Tactile-Graphics-Part3-1)  
> 15. (PDF) Guidelines for Standardizing the Design of Tactile Maps, [https\://www\.researchgate.net/publication/362722928\_Guidelines\_for\_Standardizing\_the\_Design\_of\_Tactile\_Maps\_A\_Review\_of\_Research\_and\_Best\_Practice](https://www.researchgate.net/publication/362722928_Guidelines_for_Standardizing_the_Design_of_Tactile_Maps_A_Review_of_Research_and_Best_Practice)  
> 16. Agent Skills Explained: What They Are, What They Aren't, and How, [https\://dev.to/loc\_carrre\_0d798813c662/agent-skills-explained-what-they-are-what-they-arent-and-how-to-use-them-bf9](https://dev.to/loc_carrre_0d798813c662/agent-skills-explained-what-they-are-what-they-arent-and-how-to-use-them-bf9)  
> 17. Braille \- Komputer & Telekomunikasi \- Wiki eduNitas.com, [https\://wiki.edunitas.com/IT/114-10/Braille\_6279\_eduNitas.html](https://wiki.edunitas.com/IT/114-10/Braille_6279_eduNitas.html)  
> 18. The Nemeth Braille Code for Mathematics and Science Notation 2022, [https\://www\.brailleauthority.org/sites/default/files/2024-02/Nemeth\_2022.pdf](https://www.brailleauthority.org/sites/default/files/2024-02/Nemeth_2022.pdf)  
> 19. Keying Techniques for Tactiles and Tables, [https\://www\.nationalbraille.org/forums/topic/keying-techniques-for-tactiles-and-tables/](https://www.nationalbraille.org/forums/topic/keying-techniques-for-tactiles-and-tables/)  
> 20. How to Optimize & Minify SVG Files Online: Reduce Size up to 60, [https\://zerofytools.com/blog/how-to-optimize-svg-files-reduce-file-size](https://zerofytools.com/blog/how-to-optimize-svg-files-reduce-file-size)  
> 21. Structured Outputs & JSON Mode in LLMs Explained \- AI Agents Kit, [https\://aiagentskit.com/blog/structured-outputs-and-json-mode-explained/](https://aiagentskit.com/blog/structured-outputs-and-json-mode-explained/)  
> 22. Testing LLM JSON Schema Enum Compliance \- QASkills.sh, [https\://qaskills.sh/blog/testing-llm-json-schema-enum-compliance](https://qaskills.sh/blog/testing-llm-json-schema-enum-compliance)

## Optional semantic-analysis boundary

The application may supply local Florence-2 region captions and approximate boxes as advisory context during SVG generation. These descriptions are not authoritative component names, scientific facts, or verified label-to-part relationships. OCR overlap is geometric only. The generation agent must verify suggestions against the original source and must never automatically create or approve tactile labels, Braille, keys, or relationships from them. The original source and independently verified human-reviewed content remain authoritative. See [Semantic diagram understanding](docs/semantic-understanding.md).
