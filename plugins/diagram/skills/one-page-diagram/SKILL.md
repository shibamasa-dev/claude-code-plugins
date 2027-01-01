---
name: one-page-diagram
description: 'Draws a one-page explanatory diagram as inline SVG or HTML: an architecture overview, an organization chart, a business concept or a "how it all fits together" picture, where no notation decides what a box means. Tags every element with one kind before drawing, keeps only same-kind elements side by side, gives arrows one declared meaning, uses official logos for named services and concept icons for kinds, and renders the result to check it. Use it for "draw a diagram of this", "explain this in one picture", "overview diagram", "concept diagram", "the boxes in this diagram are inconsistent", "mark up this screenshot", "before/after screenshots", or in Japanese 「図解して」「一枚図にして」「全体像を図にして」「概念図」「構成図を描いて」「組織図」「ポンチ絵」「図の枠がバラバラ」「図の粒度が揃っていない」「スクショに番号を振って」「スクショに枠を付けて」. For a sequence, state, ER or step-by-step flow diagram, or anything asked for in Mermaid or as C4, use typed-diagram. Not for generated images or illustrations, and not for data charts.'
last_reviewed: 2026-11-21
review_after: 2027-05-20
---

# one-page-diagram: one picture a first-time reader takes in at once

A one-page diagram goes wrong when its boxes mean different kinds of things: an application, the environment it runs in and a processing step all drawn as identical siblings. No notation prevents this, so each diagram declares its own kinds and is checked against them. The procedure below is the part that must be followed; the numbers in "Shape and style" are starting points.

## Which skill

Ask one question: does an existing notation already fix what a box and an arrow mean here?

| The reader asks | Skill |
|---|---|
| Who calls whom, in what order | typed-diagram (sequence) |
| What states exist and what moves between them | typed-diagram (state) |
| What steps and decisions, in order | typed-diagram (flowchart) |
| Who does which step of a process, in order | typed-diagram (swimlane) |
| What entities and how they relate | typed-diagram (ER) |
| A formal architecture document set, or C4 by name | typed-diagram |
| Who the parties are, what each is responsible for and what they use | this skill |
| How the whole thing fits together, on one page | this skill |
| Where on this screen to click, in the order of the steps; what a change looks like on screen | this skill, [references/screenshots.md](references/screenshots.md) (annotated screenshots and before/after pairs) |

A software subject does not by itself mean typed-diagram or C4: a one-page explainer of a software system follows this skill's rules. Switch to C4 only when the user asks for C4 or the deliverable is a formal architecture document set.

When the user asks for Mermaid, use typed-diagram: Mermaid cannot nest, band and place freely the way this skill needs. A sequence, state or flow diagram for a proposal or client document also goes to typed-diagram, which draws it as polished SVG as well as Mermaid.

## 1. Decide what it shows, and whether it earns its place

Sort the request before choosing how to draw it, unless whoever handed it over has done so. When nobody does, the diagram holds everything the request mentioned.

1. **What the reader has to grasp**: one thing, in a sentence, and what kind of relation it is: an order, who does what, a difference, an amount, a change, a cause, what contains what. Items that stand side by side, each one read and used by itself, have no relation to show: a list or a table is their form.
2. **The form that shows that relation.** Think of two or three, any you know and not only the ones these skills name, and pick one with a reason. It may belong to the other skill (Which skill), or not be a diagram at all. A figure whose values come from data is made the way typed-diagram's [§1](../typed-diagram/SKILL.md#1-pick-the-type-from-the-readers-question) says: by a chart skill or from the data, never by hand.
3. **Where each fact goes**: into the shape, when position, order, size or nesting can say it (what the reader opens, fills in or hands over is a thing in the diagram, beside the step that uses it and unlike a step in form, not only a word on an arrow); into a note, when the reader needs it at that spot (a number, a condition, what a mark stands for); into the caption or the text around the diagram, when no shape says it (a reason, a condition on the whole); or nowhere, when this reader takes it for granted or it does not bear on what they have to grasp. Take it out of the diagram in your mind: if the reader still grasps the sentence of step 1, it does not belong there. That the request mentions it, or that it is true, is no reason to draw it.

Made-up example, for "show why approvals are slow": that a request passes the clerk, the section manager and the director is the shape; that it waits four days at the section manager is a note there, the only emphasized spot; that it waits for the paper original is the caption; that requests are numbered by year and department is left out.

Then ask whether a diagram is the answer:

- Draw one only when the structure, flow or relationship is the point. When a short list, a table or two sentences say the same thing, write that instead and say so.
- A before/after comparison of concepts or options is a table. A before/after pair of screenshots is not a drawing: see [references/screenshots.md](references/screenshots.md). A single box is not a diagram.
- When a draft feels crowded, delete elements before adding decoration. Aim for a density a first-time reader takes in in one pass.

## 2. Decompose before drawing

Write this down before placing anything (in your working notes, not in the deliverable):

1. **List every element** the diagram needs, in the user's own terms.
2. **Declare the kinds**: at most four for this diagram, for example actor, activity, artifact and place, or application, data store and environment. Tag each element with exactly one. Drop an element that fits no kind instead of forcing it in. A container or band that only shows where other elements sit (an environment, a team, a boundary) is not a box: it gets a label, no kind tag, and does not count toward the four.
3. **Declare the diagram type**, exactly one of structure, flow or relationship. Mixed content gets a primary type; the rest is demoted to labels, numbers or the caption.
4. **Declare one meaning for arrows**, phrased as what travels along the arrow ("a request", "money", "reports to"). The arrow points the way that thing travels; who initiates (push or pull) is not drawn. Containment is nesting and sequence is numbers, not more arrow types. When two relations compete, the weaker one becomes labels or numbers.
5. **State the planned cuts**: what §1 left out, and what else goes to keep the page readable. Tell the user about a cut they may miss. More than about 9 boxes or 12 arrows is usually two diagrams; elements that always travel together are one box. Containers, bands and the legend do not count.
6. **Do not fill gaps with guesses.** When the request does not say where something runs or who owns it, leave that out and say so in the caption, or ask. When the unknown sits on an element the diagram needs, write "unconfirmed" (in the diagram's language) on that element instead of a guess.

## 3. Keep kinds from mixing

- A row, group or layer that presents a set holds elements of one kind only.
- A chain in a flow may alternate kinds from step to step, because a chain shows a path, not a set. Tag every step so the alternation stays readable.
- An element of a different kind does not get a sibling box. It goes into a containing box (an application inside its environment), a separate band (a row of actors above the systems), or an arrow label (a processing step on the arrow between two components).
- A sequence demoted from a structure diagram becomes numbers: number the arrows in order, put a numbered badge on a box for a step that happens inside it, and list the step names once in the legend. More than about eight numbered steps means the sequence is the point: draw it as a flow with typed-diagram and keep this page for the structure.
- A second relation that is not a sequence (which team uses which system) becomes position: put the used thing directly under or inside the element that uses it, and say in the legend what the alignment means. Do not add a second kind of arrow for it.
- State in the caption which viewpoint the diagram leaves out, such as sequence, placement or timing.

## 4. Shape and style

- Let the shape mirror the concept: a fan-out for one-to-many, a line for sequence, convergence for aggregation. Avoid a uniform grid of identical cards. Test: with all text removed, the structure should still say something.
- Reserve one accent color for the one or two elements the reader should look at first. Everything else is neutral.
- A kind that carries meaning (success, error, decision, external) gets one style, defined once in the legend and used every time.
- In a technical diagram that would otherwise stay abstract, show one concrete example: a real payload, value or name.
- Starting points for SVG: box positions, sizes and gaps on multiples of 4 (text baselines, label lengths and the inside of an unmodified logo are off that grid); hairline borders, no shadows; gaps narrower than about 80 px carry only a step number or one short word, with the full wording in the legend. Widen a gap before shrinking a font.
- Arrows: orthogonal or straight, never across a label and never behind a box they do not connect to. A label on an arrow sits on an opaque patch of the background color. Two arrows on the same box edge get separate attach points.

[references/svg.md](references/svg.md) has the SVG mechanics: theme variables for light and dark in one file, the accessibility attributes and the legend.

## 5. Icons

- **Named services, products and platforms get their official logo**, unmodified. Never recolor, redraw or stretch one, and never invent a look-alike; with no official logo, use a text label.
- **A kind can carry a concept icon** (a person for actors, a cylinder for data stores, a document for artifacts) from one icon set. Use it when it lets the reader tell kinds apart at a glance, give every element of that kind the same icon, and list it in the legend. A box that already shows a logo does not also get the concept icon. An icon that only decorates one box, or an emoji, stays out.

[references/icons.md](references/icons.md) has the sources, the search step, dark-mode variants and how to inline them.

## 6. Output form

- A host that renders HTML inline (an artifact, a widget, a preview pane): inline SVG in HTML.
- A file to share or publish: one self-contained HTML file, light and dark in the same file, no network needed to render. Write it to the path the user names; otherwise next to the document it illustrates, or to `diagrams/<slug>.html` under the working directory when there is no such document.
- A Markdown document the user will version: a fenced Mermaid block through typed-diagram, or the SVG saved next to the document and referenced as an image.
- A diagram the user will keep editing by hand: offer an editable format such as Excalidraw or draw.io.

### Several points on one figure

When the reply or the document makes two or more points about the same picture (two weak spots in one architecture, two hand-offs in one organization), step through them on the one figure instead of drawing it again per point. The layout and every color stay; only emphasis moves: the elements of the current point get a thicker outline, the rest fade, and the starting element can carry a short badge. Use it only with two or more points. When each point needs different elements drawn, draw separate figures.

1. Tag the SVG: `data-box="<id>"` on the `<g>` of each box or band a point can focus; `data-arrow="<id>"` on the `<g>` that holds an arrow together with its label. Untagged elements (legend, caption, background) are never dimmed. The SVG holds no color values: take colors from classes that use the variables in [references/svg.md](references/svg.md); the stepper output carries their values for light and dark. No `#` followed by three or more hex characters anywhere, including `url(#...)` references: name ids like `ov-ah`, not `ab1-arrow`.
2. Write the spec as JSON in the session scratchpad: `title`; `svg` (the markup) or `svgFile` (a path relative to the spec); optional `lead`, `source` (`{label, text}`: the request the figure answers) and `labels` (`{back, next, all}` in the reader's language); `steps`, each `{name, focus: [ids], here: <box id>, mark: <badge text>, point: <one-line conclusion>}`. `here` must be a box in `focus`; `mark` needs `here`.
3. Run it:

   ```sh
   node "${CLAUDE_PLUGIN_ROOT}/scripts/stepper/stepper.mjs" "<scratchpad>/steps.json" --out "<scratchpad>/steps.html" --preview "<scratchpad>/steps-preview"
   ```

   Replace `<scratchpad>` with the session scratchpad's absolute path. It refuses a spec with no title, an SVG that does not start with `<svg`, a hex or `rgb()` color value in the SVG (named colors such as `white` are not caught, so keep to the variables), a script element or event attribute, fewer than two steps, a focus id not in the SVG, or a bad `here` or `mark`, and prints why.
4. Use the fragment (`--out`, or stdout): pass it to the host's HTML widget, or put it inside the deliverable HTML file. `--preview` writes `light.html` and `dark.html` around it; look at every step and the whole figure in both (§7).
5. Write every point in the reply text as well, as the script's last line prints them: previews, notifications and summaries do not show the figure, and a reader who never clicks Next misses the later points. Without the script the point list is still readable.

Where HTML cannot be shown (Mermaid only, a static image, a printed document), number the points on the one figure as §3 does for a demoted sequence, and list one conclusion per number under it.

Downloaded icons, screenshots taken to check the rendering and any generator script are working files: keep them in the session scratchpad (the system temp directory when there is none), not next to the deliverable.

## 7. Validate before delivering

1. **Same-kind check**: for every row, group and layer that presents a set, read out the tags. All the same, or fix it.
2. **Legend check**: the legend lists every kind, every semantic style, every concept icon and the arrow meaning. Nothing appears in the diagram that the legend does not explain.
3. **Render and look**: open the result the way the reader will (the host's preview, a browser, or a headless screenshot such as `chrome --headless --screenshot="<scratchpad>/diagram-check.png" --window-size=1600,1000 file.html`) and look at it in both themes. When headless Chrome cannot start (a sandboxed shell often blocks it), serve the folder on localhost and open it with the host's browser tool. Check that every label fits its box, no arrow crosses text, nothing is clipped, and every icon is visible on its background. With the stepper, open both preview pages and look at every step and the whole figure.
4. Fix what you find and render again, twice at most. Then deliver, and name any defect that remains.

When you could not render it, say "not visually checked" in the reply. Do not describe the diagram's look as verified.
