# Interface accessibility

The NiceGUI interface is designed to keep its controls and workflow usable with a keyboard and screen reader. The tactile artwork previews are intentionally treated as visual-only content; this does not make the surrounding application controls inaccessible.

## Keyboard operation

- Use Tab and Shift+Tab to move through the skip link, upload control, instruction fields, generation/refinement controls, and download controls.
- Activate links and buttons with Enter or Space using native browser semantics.
- The skip link moves past the application header to the main workspace.
- Focus indicators remain visible and are not removed by the theme.
- The layout reflows on narrow viewports instead of forcing two columns side by side.

## Screen-reader feedback

- The workspace uses header and main landmarks and a logical heading hierarchy.
- Upload, initial-instruction, refinement, generation, and download controls have visible labels or explicit accessible names.
- A polite status region announces meaningful workflow changes, such as upload completion, generation start, and generated SVG readiness.
- Errors are exposed in an assertive alert region as well as a visible notification.
- The detailed streaming log is not a live region, avoiding continuous interruptions from token output.
- Artwork previews have adjacent text explaining that their visual content is not described to screen readers.

## Upload validation

Raster uploads are checked against their file extension and actual image format, and images above the configured pixel-count limit are rejected before local analysis. SVG uploads are parsed with defused XML handling and then checked by the existing SVG safety validator.

## Scope and verification

GitHub Actions runs an axe-core WCAG scan against the rendered interface and keyboard smoke tests. Python tests verify key accessibility contracts and upload validation. These automated checks do not replace manual keyboard and screen-reader testing with combinations such as NVDA + Firefox/Chrome, JAWS + Chrome/Edge, and VoiceOver + Safari. NiceGUI and browser/Quasar updates can change rendered accessibility semantics, so verify the live interface after dependency upgrades.

The image content itself is not made accessible by these UI changes. Add a human-authored text description workflow separately if image-content access becomes a requirement.


## Semantic review content

Optional Florence-2 region descriptions are exposed as text in the local-analysis findings area. They are unverified suggestions, not accessible names for the source image or generated SVG. Reviewers must compare them with the original and must not treat geometric OCR overlaps as confirmed relationships. The semantic action and its completion/failure status are presented through the same UI status and progress mechanisms as the other local operations.
