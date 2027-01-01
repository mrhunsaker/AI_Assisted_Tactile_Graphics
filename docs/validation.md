# SVG safety and structural validation

## Two separate validation layers

Both SVG generation routes—the configured LLM route and the local SlimSAM route—use two conceptually different checks:

1. **SVG safety gate**: rejects selected active content and external resource references in uploaded and generated SVG.
2. **Structural tactile-SVG validator**: checks a subset of XML, Inkscape layer, braille-text, geometry, and component rules.

A file can pass the safety gate and still have structural errors. A structurally valid file is not necessarily safe in every renderer. Neither check certifies tactile readability or BANA compliance.

## 1. SVG safety gate

The application parses SVG with defusedxml and rejects:
- script, foreignObject, iframe, object, embed, audio, video, and SMIL animation elements;
- attributes whose names begin with `on` (event handlers), plus `xml:base`;
- non-fragment href/src references;
- JavaScript and HTML data URL patterns;
- CSS `url()` references that do not point to a local fragment, including URLs obfuscated with CSS escapes or comments;
- CSS `@import` rules, CSS transforms/animations, individual transform properties, motion-path geometry, and external xml-stylesheet processing instructions.

This is a conservative allow/reject gate, not a full sanitizer. It does not rewrite the SVG, normalize all CSS, or guarantee safety against every renderer-specific feature. Inspect files before opening them in desktop software. The standalone Python and Node validators do not replace this application safety gate.

## 2. Python validator

The Python implementation is `validate_tactile_svg.py`. The NiceGUI application calls it through `app/validator.py`. It reports:
- `valid`: whether the report contains zero errors;
- `error_count` and `warning_count`;
- issue identifiers, severity, message, element ID and optional details;
- metrics such as layer count, UEB token count, and component variety.

The implementation covers rules VR-01 through VR-09, with approximate geometry where noted.

| Rule | Implemented check | Severity / caveat |
|---|---|---|
| VR-01 | XML well-formedness, SVG root, required Inkscape and Sodipodi namespace declarations | Errors |
| VR-02 | Top-level groups should be editable Inkscape layers with labels and not be locked | Errors |
| VR-03 | Text and tspan content should contain only six-dot Unicode Braille pattern characters and whitespace | Errors; not a complete UEB linguistic check |
| VR-04 | Reject textPath and rotated/skewed transforms on text and the designated UEB label layer | Errors |
| VR-05 | Approximate label-box and vector-Braille-dot clearance against textures, primary lines, lead lines, point symbols, and key/legend artwork, including nested affine transforms and physical viewBox mapping | Errors; selected primitive types and estimated text boxes only |
| VR-06 | Limit the number of distinct fills/textures, line styles, and point-symbol types | Errors; counts are based on selected SVG attributes/elements |
| VR-07 | Warn about short primary/lead lines, small circular point symbols, and small rectangular textured areas | Warnings |
| VR-08 | Compare detected braille abbreviation tokens with a supplied companion document | Warning if no companion supplied and tokens exist; errors for missing tokens when companion text is supplied |
| VR-09 | Check drawable element bounds, including raster images, against physical page dimensions after supported transforms and preserveAspectRatio/viewBox mapping; unresolved `<use>` geometry and nested SVG viewports fail closed | Errors; unsupported mappings and geometry are reported rather than guessed |
| VR-10 | When an output profile is supplied, require SVG physical dimensions to match the selected paper and keep printable artwork inside configured X/Y margins; nonprinting page-guide layer is exempt | Errors; profile/page mismatch and margin intrusions are reported separately |

### Geometry caveats

The Python validator uses simplified bounding-box calculations. It composes common affine transforms and accounts for viewBox mapping and preserveAspectRatio, but it does not implement the full SVG rendering model, nested SVG viewports, `<use>` reference resolution, exact path extrema, text shaping, font metrics, clipping, filters, marker expansion, or renderer layout. Text boxes are estimated from character count and nominal spacing. It therefore cannot prove that all elements have correct physical clearance. A passing result is a static check of the implemented subset, not a physical measurement.

Both application generation routes now pass their generated companion worksheet into the validator, so VR-08 parity is evaluated in the UI workflow. The application also supplies the selected output profile for VR-10 page-size and printable-margin checks. The standalone Python CLI can accept a companion document for VR-08; output-profile checks are available through the Python API.

### Run the Python validator

```bash
uv run python validate_tactile_svg.py graphic.svg --standards prompts/generate-tactile-graphics-standards.json --json
```

Optional companion parity:

```bash
uv run python validate_tactile_svg.py graphic.svg --standards prompts/generate-tactile-graphics-standards.json --companion companion.txt --json
```

## 3. Node.js validator

The Node implementation is `validate-tactile-svg.ts` and uses fast-xml-parser. It provides parallel checks for well-formedness, Inkscape layers, Braille text, rotation, label clearance, component variety, minimum dimensions, physical page bounds, and optional companion-key parity.

The implementations share the principal structural rules, but their geometry engines remain approximations and may differ for complex paths or unsupported SVG features. Neither validator is a full SVG renderer or a replacement for the application safety gate.

Run:

```bash
npm install
node validate-tactile-svg.ts graphic.svg --json
```

Use `--companion` when checking companion-document key parity. See the CLI help for the exact options available in the checked-out version.

## 4. Generation-time behavior

After an SVG candidate is returned by the LLM or assembled by SlimSAM:

1. The application applies the SVG safety gate.
2. If the gate raises an error, the candidate is rejected and is not installed as the current SVG.
3. If the safety gate passes, the Python structural validator runs.
4. The report is displayed. Structural errors block SVG download; warnings alone do not.
5. The candidate remains available for inspection or refinement even when structural errors prevent export.

This behavior supports iterative authoring without presenting an error-marked candidate as export-ready. A zero-error result is still only a static check of the implemented subset, not certification or proof of tactile readability.

## 5. Standards and human review

The prompt guidance is a machine-readable design specification with references to BANA's 2022 tactile graphics guidance and NLS Specification 800. Some production-specific parameters require local calibration to the target embosser or microcapsule system.

The project does not contain the separate human BANA compliance checklist that the project owner intends to supply. Do not invent or infer that checklist. Qualified review must verify at least:
- correctness and completeness of the figure's meaning;
- UEB transcription, contractions, symbols, and key/legend content;
- spacing and tactile discrimination in the actual production medium;
- page size, orientation, physical dimensions, and embosser settings;
- readability with tactile readers and the intended audience;
- current authoritative standards and institutional requirements.

Physical test embossing is required before production use.
