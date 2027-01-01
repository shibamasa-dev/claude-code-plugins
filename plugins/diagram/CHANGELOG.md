# Changelog

Changes to the diagram plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are the `version` in plugin.json.

## [0.4.0] - 2027-01-01

### Added
- `one-page-diagram` §1, used by `typed-diagram` too: sort the request before drawing. What the reader has to grasp, two or three forms compared (not limited to the ones the skills name), and which facts go into a shape, a note, the text around the diagram or nowhere. That the request mentioned something is no reason to draw it

### Changed
- `typed-diagram`: the table of types is the common cases, not the whole choice. When none answers the question, it uses the notation or chart form that does instead of bending the nearest type, and a figure whose values come from data goes to a chart skill or is drawn from the data (`one-page-diagram` points there too). When a table or a sentence is the form, it gives that and draws nothing; it tells the user what was left out of the request

## [0.3.1] - 2026-12-22

### Changed
- typed-diagram, one-page-diagram: the render-check commands write to the session scratchpad, as the skills' own rule on working files says, instead of the system temp directory.

## [0.3.0] - 2026-12-14

### Added
- `one-page-diagram` `references/screenshots.md`: annotated screenshots and before/after pairs, written as what the reader needs from each mark. Numbered markers carry the step numbers of the text, a box goes on the control the reader acts on, a callout says only what the text does not; one mark style across a document, colored against the screenshot so it reads in light and dark pages; each screenshot is cropped so its labels read at the page's width, and a crowded one is split into crops. A before/after pair has the same crop and size with the difference marked in both. Marks go on a copy; the original stays the clipping with its source and date. Both skills' "Which skill" sections route screenshot markup to it

### Changed
- `one-page-diagram` §1: "a before/after comparison is a table" applies to concepts and options, not to a pair of screenshots; §6: only screenshots taken to check the rendering are working files

## [0.2.0] - 2026-11-24

### Added
- Stepper (`scripts/stepper/stepper.mjs`, used by both skills): walks the reader through two or more points on one SVG figure with Back / Next and a whole-figure view. It checks the spec first (title, an `<svg>`, no hex or `rgb()` color values, no script element or event attribute, two or more steps, focus ids present in the figure, a valid `here` and `mark`) and writes an HTML fragment plus light and dark preview pages. Emphasis is opacity and stroke width only, so every element keeps its color; the point list is readable without JavaScript. Ported from the MIT-licensed stepper in u-ichi/agent-plugins, with colors taken from `references/svg.md` instead of a widget host's variables
- `typed-diagram`: a hand-drawn SVG in HTML output for documents read as a finished piece (proposals, client reports, slides, shared pages), next to Mermaid for Markdown in a repo. `references/svg-notation.md` says how each notation looks in SVG and how to lay it out and check it
- `one-page-diagram` and `typed-diagram`: a section on several points on one figure, with the numbered fallback where HTML cannot be shown
- `references/svg.md`: `--pill`, `--badge` and `--badge-ink` in both themes
- Tests: `tests/run-all.sh` runs the stepper's `node --test` suite

## [0.1.0] - 2026-11-21

### Added
- `one-page-diagram` skill: draws a one-page explanatory diagram (architecture overview, organization, business concept) as inline SVG or HTML. Every element gets one kind from a set of at most four declared for the diagram, only same-kind elements sit side by side, arrows carry one declared meaning, and the caption says which viewpoint was left out. Named services get their official logo and kinds can carry a concept icon
- `typed-diagram` skill: draws a diagram whose notation already fixes what boxes and arrows mean (flowchart, swimlane, sequence, state, ER, component, C4), in Mermaid by default. It picks the type from the question the reader asks, keeps one meaning per box, and splits a figure instead of mixing kinds
- Both skills render the result and look at it before delivering, and say so when they could not
