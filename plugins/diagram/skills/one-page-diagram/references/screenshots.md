# Annotated screenshots and before/after pairs

A how-to shows most of its steps as screenshots. The reader holds the text in one hand and their own screen in the other: a mark on the screenshot tells them where on that busy screen to look, and which step of the text they are on. Everything below serves those two needs. How the marks are drawn (tool, shapes, exact sizes) is yours to choose.

## What a mark is for

- **A numbered marker** matches a step in the text. The text says "1. Open Settings. 2. Under Notifications, turn on Email digest. 3. Press Save."; the screenshot carries 1, 2 and 3 beside those three controls. The number on the image is the step's number in the text, never a separate count. Put the marker next to the control, not on its label.
- **A box or highlight** goes around the control the reader acts on, so they find it without reading every label. It does not cover the control's own label.
- **A callout** is a few words on the image, for what the reader needs at that spot and the text does not already say there (the value to type, "scroll down for this"). A callout that repeats the step's sentence is noise.
- The text still names each control ("press **Save**"), so the steps read without the image: for a screen reader, a print in which the image is small, or a reader who skips images.

Example: a settings screen with two marks. A box around the Email digest toggle with a 2 beside it, a box around Save with a 3 beside it, and the callout "off by default" under the toggle. Step 1 (open Settings) is the screenshot before this one, so it is not marked here.

Crop every screenshot to the part of the screen its steps need, keeping enough around it (a window title, a menu bar, a panel heading) for the reader to find the same place on their own screen. A whole window shrunk to the page's width leaves the controls' labels too small to read; at the width the page shows it, the labels should read about as easily as the text around them. A crop edge does not cut through a line of text or a control. When marks start to cover what the reader must see, or two markers sit so close that the reader cannot tell which control each belongs to, split the screenshot: one crop per step or per group of steps.

## One style across a document

Every marked screenshot in one document uses the same marker shape and size, the same box line, the same callout look and the same accent. A reader who has learned that a numbered circle means "a step" in the first screenshot should not meet a square in the third. Define the style once (CSS classes, a drawing function, a preset in the editor) and reuse it.

A screenshot does not change with the page's light or dark theme, so marks are colored against the screenshot, not against the page. An accent with a contrasting outline or halo (a light edge around a dark mark, or the other way round) stays visible on light and dark screen content alike. Numbers and boxes carry the meaning; color alone does not, because the page may be printed in black and white.

## Before/after pairs

A before/after pair helps when the reader needs to see what a change does and the difference is visible on the screen: a setting turned on, an output that improved, a layout that was fixed. When the difference is one value or one word, a sentence or a table row says it better than two images.

The two halves are made comparable so the eye goes straight to the difference:

- the same crop of the same screen, at the same size and scale, each labeled in the document's language ("Before", "After"); side by side when each half still reads at half the page's width, stacked otherwise;
- the difference marked in both halves with the same box at the same position, and no step number (numbers are for steps); when the difference is a whole region (a list that got shorter, a panel that appeared), the box goes around that region, not around a heading inside it; everything else left as it is;
- one sentence before the pair saying what changed and what to look at.

This is a pair of screenshots, not a drawn comparison: a comparison of concepts or options is still a table (SKILL.md §1).

## The original stays a clipping

- The screenshot itself is not redrawn or retouched: no painting over controls, no edited values or text. A screenshot is evidence of what the screen showed.
- Before marking, look at the original at full size for what must not leave (names, personal data, tokens or keys, internal URLs, other people's messages, notifications). Crop or blur those on the copy first; then mark.
- Marks go on a copy. The original keeps its source and the date it was taken, and stays where the document keeps its clippings. The document embeds the marked copy, under the name the document's plan uses for that image (for writing's doc-flow, the string in the outline's Clippings entry).

One way that leaves the original untouched: an SVG whose `viewBox` is the screenshot's size in pixels, with the screenshot as an `<image>` and the marks drawn on top, so mark positions are the pixel positions of the controls. Export it to PNG when the document needs a raster image, or when the page loads the SVG through `<img>` (an SVG loaded that way does not load the screenshot it points to; inline it in the HTML instead, or put the screenshot in as a data URI).

```html
<svg viewBox="0 0 1280 800" role="img" aria-label="Settings screen: step 2, the Email digest toggle; step 3, Save">
  <image href="settings.png" width="1280" height="800"/>
  <rect class="mark-box" x="912" y="236" width="96" height="40" rx="6"/>
  <circle class="mark-num" cx="890" cy="256" r="16"/><text class="mark-num-text" x="890" y="262">2</text>
  <rect class="mark-box" x="1060" y="700" width="120" height="48" rx="6"/>
  <circle class="mark-num" cx="1038" cy="724" r="16"/><text class="mark-num-text" x="1038" y="730">3</text>
</svg>
```

An image library or an image editor does the same. Whatever the tool, keep the style in one place.

Alt text says what the screenshot shows and which steps are marked, as the `aria-label` above does.

## Look at it before delivering

Look at the marked screenshot at the size the reader will see it, inside the page, in the page's light and dark themes:

- every number can be read and sits beside the right control, and the numbers match the steps in the text;
- no box or callout hides a label the reader needs;
- the marks stand out from the screenshot in both page themes; a light screenshot on a dark page has an edge (a thin border), so it does not float;
- in a before/after pair, the two halves line up and the marked difference is the first thing the eye finds.

Fix what you find and look again. When you could not look at it, say "not visually checked".
