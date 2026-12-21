# Validation

The repository includes the standalone Python validator (`validate_tactile_svg.py`) and Node.js 24+ TypeScript validator (`validate-tactile-svg.ts`). Both are extracted into separate source files from the original research markdown. The Python validator is used by the NiceGUI app.

The Python validator implements the machine-checkable structural and geometry rules in the included skill specification (VR-01 through VR-08). The Node.js validator provides a parallel XML-focused check for well-formedness, Inkscape layers, Braille text, rotation, component variety, minimum dimensions, and companion-key parity; its current implementation does not perform the Python validator's label-clearance geometry check. They are **not a substitute for your human-generated BANA compliance checklist**. That checklist has not yet been supplied and is not embedded or inferred by this project. Once you upload it, it can be added as a separate human-review workflow/artifact.

Run Python validation:

```bash
python validate_tactile_svg.py graphic.svg --standards prompts/generate-tactile-graphics-standards.json --json
```

Run Node validation (Node.js 24+):

```bash
npm install
node validate-tactile-svg.ts graphic.svg --json
```

The Node validator supports optional companion embossing document parity with `--companion`. The Python CLI supports both `--companion` and `--standards`. Review every result and physically test-emboss the graphic.
