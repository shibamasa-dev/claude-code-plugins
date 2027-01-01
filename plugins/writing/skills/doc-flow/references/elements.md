# Elements

How each element of a document is written, wherever it appears. These rules hold for every document type. Read this file in step 4 for what goes into a figure, the figures, charts, screenshots and clippings, and in step 5 for Sentences and the elements the body uses.

Who decides what:

- This file: the form of an element (how a table, a figure or a link is written).
- The type's reference: whether the type needs the element, how much of it and where (a proposal's prose limit, an article's link cards).
- The project's `writing-guide.md`, under Notation and layout: the values a project chooses (the date format, the figure label, the cover fields, the terms). The user's guide (`~/.claude/writing/writing-guide.md`) has the same section for values the user keeps in every project.
- Other skills: how to make it (a diagram skill draws figures, a chart skill draws charts, a sentence skill polishes prose).

When they disagree, the project's guide wins over the user's guide, the user's guide over the type's reference, and the type's reference over this file.

Three rules here are adapted from [minorun365/minorun-blog-skill](https://github.com/minorun365/minorun-blog-skill) (Apache-2.0): splitting paragraphs, a number next to its source, and an error message quoted as printed. See the plugin's `THIRD-PARTY-NOTICES.md`.

## Headings

- One H1, the title. Below it, levels go down one at a time: no H3 straight under the H1, no H4 under an H2. `doccheck.py check` reports a skip as `heading-skip`.
- Choose claim-style ("Most leaks start from shared passwords") or noun-style ("Leak causes") for the chapter headings of one document, and keep the choice at each level. A claim-style heading is the chapter's claim; the first sentence then goes on to what follows from it, not the heading again in other words.
- Number headings only when their order means something, or when the text refers to them by number.
- Refer to another section by what it says, with the number at most beside it ("the retry settings in 5.1"). A bare number ("see 5.1, items 2 and 3") sends the reader back to look it up. A contract is the exception: there the article number is the reference.
- No emoji or symbols as heading markers.

Not for: a heading over a single short paragraph. Merge it into its neighbor.

## Paragraphs and emphasis

- A chapter or section opens by doing what it is there for, not by announcing it ("This chapter explains the three options" before the options): the first sentence states its point. A blog article's one sentence after the reader's problem is the exception (`blog-article.md` Body).
- A paragraph holds one point and its reason. Before splitting a long paragraph, cut what the reader does not need; do not cut a fact they need for the next step.
- Bold marks the one phrase in a paragraph that the reader must not miss: at most one per paragraph, and the same kind of phrase across the document (always the decision, or always the number). Bold everywhere marks nothing.
- A callout (a note, warning or tip box) holds one thing the reader must act on or avoid at that point. Two callouts in a row, or one per section, stop being seen.
- No emoji in documents for outside readers unless the guide allows them.
- The main statement and its supporting detail look different, so the reader can skim the main line and stop where they need the detail: the how set smaller, indented or in a note under the statement ("Approvals drop to one step" above a smaller line on which approver is removed and how).

Not for: a callout or bold to make up for a sentence that buries its point. Rewrite the sentence.

## Sentences

- Who acts decides the voice. An action a person takes on purpose is in the active voice, with the person named; what the system does on its own is in the passive voice (「担当者が金額を確定する」「確定すると、差分が記録される」). The reader then sees where the person's part ends and the system takes over, which is where they act, wait or check. Writing everything in the active voice erases that line.
- A word business documents rarely use makes the reader stop and translate it. Use the plain word that says the same (「正本」 → 「基準にする版」, 「導出」 → 「求める」, 「帰結」 → 「結果」, 「退行」 → 「以前動いていた機能が動かなくなる」). A term established in the reader's field stays: they read it faster than the plain word.
- A word that leaves the reader to guess what is meant (「適切に」「効果的に」「様々な」「柔軟に」「しっかり」) is replaced by what to do and how (for 「適切に設定する」, the value to set). Readers who fill in the meaning themselves each fill it in differently. "Important" (「重要」) comes with its reason, or goes.

Not for: a contract, whose voice and terms its own conventions decide.

## Lists

- Numbered only when the order matters (steps, a ranking); otherwise bullets.
- Three or more items that each carry the same attributes (a name, a cost, an owner) are a table, not a list.

Not for: two items. Write them in the sentence.

## Tables

- A table is for what the reader compares or scans: options side by side, items with the same attributes. A list of facts the reader reads once is prose or a figure.
- Case narratives and a chronological story stay prose, in every type: a table drops the cause and effect that carries them. An overview table of cases is for a reader who compares the cases on the same attributes (cost, period, result), and sits next to the narratives, not in their place.
- One column per question the reader asks of the rows; the column heading names it, with the unit when the column holds numbers.
- A cell holds one or two items. When a cell needs a sentence of explanation, the explanation belongs in the sentence above the table, or the row belongs in another table. Moving paragraphs into cells does not make them shorter.
- A note below the table that sends the reader back into it belongs in the cell it is about.
- A number that is in a table is not repeated in the text; the text says what the number means.
- Every row has the same number of columns. A `|` inside a cell, or a cell edited after the table was built, shifts every column after it: look at the rendered table.

Not for: one or two rows, or a single column. Write a sentence or a list.

## What goes into a figure

Settle this from the chapter's content, before anything is drawn and before the text is final. When nobody does, the facts stay in paragraphs and tables with a figure set beside them, or the figure holds everything the writer knows.

1. **What the reader has to grasp**: one thing per figure, in a sentence, and what kind of relation it is: an order, who does what, a difference, an amount, a change, a cause, what contains what, a real thing to look at. Items that stand side by side, each one read and used by itself, have no relation to show: their form is the list or the table they are in, and a picture of them is one more thing to read. Stop here for those.
2. **The form that shows that relation.** Think of two or three, any you know and not only the ones named here or in a skill, pick one, and say why in a line of `material.md`. A table, a clipping or one sentence can win. A table whose cells are sentences is still text: when its rows do relate (one leads to the next, before against after), ask the same of it.
3. **Where each fact goes.** Take every fact the chapter holds now, the ones in its tables too:
   - the shape of the figure, when position, order, size or nesting can say it. What the reader opens, fills in or hands over is a thing in the figure, beside the step that uses it and unlike a step in form, not only a word on an arrow
   - a note in the figure, when the reader needs it at that spot and would otherwise go and find it in the text: a number, a condition, what a mark stands for
   - the text, when no shape says it: a reason, a condition on the whole
   - left out, when this reader takes it for granted, when another part of the document tells it at the place they use it, or when it does not bear on what they have to grasp. Take it out of the figure in your mind: if the reader still grasps the sentence of step 1, it does not belong in the figure. Out of the figure is not yet out of the document: a fact this chapter's reader still needs goes to the text, a table or another figure. That it is true, or that it was in the material or the request, is no reason to draw it. When the reader loses something by it, note what in `material.md`
4. **After drawing**, delete the sentences and the table rows that say what the figure now shows; what they say beyond that (a condition, a source) stays. A table stays beside a figure only when the reader comes back to it to look something up that the document has nowhere else. A figure that was already there and does its job stays as it is. Then look at the figure with its title and nothing else: the reader gets the point from that.

Made-up example, for a chapter on why approvals are slow:

| Fact | Goes to |
|---|---|
| A request passes the clerk, the section manager and the director, in that order | the shape |
| It waits four days on average at the section manager | a note at that step, the only emphasized spot |
| It waits there because the paper original has to arrive | the text |
| The requests are numbered by year and department | left out: true, but it does not bear on why they are slow |

A process with several steps and more than one actor or a branch, where the reader needs the order (who does what, and when), is a flow figure: text alone leaves the reader to draw it in their head. One actor's straight sequence is a numbered list.

Not for: what one sentence says as well, or a list of words in boxes with no relation between them.

## Figures

- One look across one document: the same fonts, colors, line weights and arrow styles in every figure.
- One or two sentences before each figure say what it shows and what to see in it. The caption under it is one line; a caption that needs more is part of those sentences, or the figure is the wrong one. When the figure alone does not make its point obvious (a reader who looks at figures first will miss it), that one line says what to read from it ("Requests wait longest at the second approval"), not only what the figure is.
- Emphasis (a strong color, a thick line, a callout) goes only on what the reader should look at; the rest stays neutral (grey, thin). The legend says what the emphasis means. Emphasis on everything marks nothing, as with bold in text.
- Alt text is not seen in a rendered or printed page, so it does not count as that explanation. Write it anyway, for screen readers and for when the image does not load.
- No meaning carried by color alone: documents are often printed in black and white, and some readers do not see the difference. Add a label, a pattern or a line style, and say in a legend what each means.
- The boxes of one figure stand for one kind of thing (components, steps, people, states). Say which in the caption or the legend. When steps and components want to share a figure, draw two figures. What passes between the steps (What goes into a figure) is not a second kind of box: give it a form of its own and name it in the legend.
- What is not decided yet (a later phase, an option not chosen) is drawn apart from what is: a dashed line or a note, explained in the legend. A connection nobody has confirmed is not drawn as a line.
- Two figures that differ in one place are one figure and a table, or the difference is what stands out (color, position, weight) while the rest stays in the same place.
- A component diagram that names services or products shows their official icons, so the reader knows what it is about before reading the labels. Take them from the vendor's own icon set, with its terms of use; never draw a look-alike. A box with no published icon (an in-house system, a generic channel such as email) gets none. Flows and concept diagrams need none.

## Data charts

- Above the chart, up to two lines: the claim the reader should take from it ("Incidents halved after the second year"), then what was measured (the unit, the population, the source: "Incidents per 1,000 staff, all branches, internal log"). When the chart only shows data without a claim, the second line alone is its title. Units on every axis, and the source and date of the data under it.
- Partial or preliminary data (a year still in progress, an estimate, a forecast) is drawn differently from final data (a lighter fill, a dashed line) and labeled ("2026: through September"). A bar for a part of a year set beside full years reads as a drop.
- What would make the chart read stronger than it is gets one line next to it: categories left out, a unit or a method that changes across the series, a y-axis that does not start at zero. See also Numbers, units and dates.

Not for: two or three numbers. Put them in a sentence or a small table.

## Screenshots and clippings

- A clipping is a screenshot or an excerpt of a source: a page, a table, a document. It carries its source and the date it was read (for a web page, the URL). A screenshot of your own run (a terminal, a screen, a log) is a clipping too; its source is the run, with the date it was taken.
- The reader sees at a glance which images are evidence from a source and which you made: an excerpt, the line on what it shows and its source line stay together as one unit, set off from your own figures and screenshots the same way throughout the document (a rule down the left side, for example).
- An embed (a live slide or page in a frame, yours or someone else's) is for a slide or a page whose neighbors the reader will want to turn through as well. When one slide or one table makes the point, a clipping does it better.
- The reader still gets the point when an embed does not show (print, a PDF, an HTML file opened from disk, a viewer that blocks outside frames, a site that refuses to be framed, a page behind a sign-in): the text next to the frame says what to look at in it and gives the title, the link and the source details a clipping carries (for a deck, also the slide number and the speaker). Before choosing an embed, check that the site allows framing and that the place the document is delivered to shows it. On 2026-12-15, for example, Speaker Deck's player page let any site frame it (`frame-ancestors *`) and opened at the slide given in `?slide=N`; learn.microsoft.com allowed only the sites on its own list.
- Someone else's deck is embedded or linked, not copied into the document's files; a clipping of one slide, with its source, is still a clipping.
- On a phone the text of an embedded slide is small: look at the rendered page at that width when the reader may use one.
- One or two sentences before a screenshot say which operation it shows and in what state ("After the approver presses Approve: the request moves to the Done list").
- Marks on a screenshot serve the steps in the text: a number beside each control that is the step's number in the text, a box around the control the reader acts on, a callout of a few words only for what the text does not say there. The text still names each control. One mark style across the document. Crop to the part of the screen the steps need, so the labels read at the page's width; when marks crowd it, split it into crops.
- A before/after pair shows a change the reader must see on the screen: the same crop at the same size, labeled, with the difference marked in both halves. When the difference is a value or a word, a sentence says it.
- Marks go on a copy; the original stays the clipping, with its source and date, and is not retouched. The document embeds the marked copy under the name its plan uses. How to mark (style, contrast against the screenshot, checking it in light and dark): the `diagram` plugin's `one-page-diagram` skill, `references/screenshots.md`.
- Before sending, look at every image at full size for what this reader must not see: another client's name, personal data, tokens or keys, internal URLs when the reader is outside, other people's messages, notifications in the corner. Blur or crop them; do not rely on a small size to hide them.

Not for: a page the reader can open themselves, when the text only needs to point at it. Link it.

## Code and commands

- Code, commands, file paths and settings in code formatting: a fenced block with its language, or inline code.
- A command the reader will run is written as it runs: no prompt sign, no output mixed into the same block. Output goes in its own block, marked as output.
- An error message is quoted exactly as printed, in a code block, so a reader can search for it.
- Say which version the code or command was run with when the result depends on it.

Not for: a long listing in the body. Link the file, or move it to an appendix, and show the lines that matter.

## Citations and quotes

- A claim or a number from a source names the source where the claim or number is: in the same sentence, the same cell, or a footnote marker on it. Not one list of sources at the end for the whole document.
- A source named in the sentence (a paper, a report, a vendor page) attributes the claim. When the number decides something for the reader (a cost, a threshold, the figure the argument rests on), name it precisely enough to find the number in it: the page, section or table, not only the title ("2025 white paper, p. 42, Table 3"). A reader who checks that number and cannot find it doubts the rest.
- Where two independent sources agree on a claim the argument rests on, name both: the reader trusts it more. A source that others only repeat counts as one. One good source is enough when there is no second.
- A quote is marked as a quote and keeps the exact words. A cut inside it is marked, and a quote is not reworded to fit the sentence.
- What the document says about the reader's own organization (how many companies or sites, who uses what, how widely) rests on something too: who said it or which material, and how far that went. Note it in `material.md`. Beyond that, write the narrower wording ("the head office uses it", not "all six companies of the group use it company-wide") or leave it out: the reader knows these facts best and notices first.

Not for: quoting where a summary with the source would do.

## Links

- The link text says where it leads ("the release notes for 2.3"), not "here" or a bare URL in running text.
- A pointer to another document is there because this document's reader needs that page for this question. Having been asked in the same meeting is not such a reason: a report that opens with "(Your question about the approval workflow is on another page.)" turns the reader to another matter before it has begun its own. Send the other page on its own.
- When the document goes out as paper or PDF, the URL is written out next to the link text, because the reader cannot click it.
- A page that changes (a price, a status, a document under revision) carries the date it was read.
Not for: a page the reader cannot open (for an outside reader, an internal tool or a private repository). Say what is there instead.

## Terms and abbreviations

- One name per thing, and one thing per name, across the whole document. Two names for one thing read as two things; one name for two things hides the difference.
- Use the reader's word for a thing, not the internal name of the team that builds it. What the reader was given or sees on a screen is called what it says there.
- An abbreviation or a term the reader may not know is defined on first use, in the text; once defined, it stays the same.
- Options carry labels from one series only ("Option A, Option B"); a second axis gets names, not a second series of letters.
- Words that depend on a count ("both", "the two options") are checked again when an option is added or removed.
- A name claims no more than the thing is: one script is not a "platform", a trial is not a "rollout", a sample is not "all". A name chosen to sound bigger reads as a claim, and the reader checks it.
- Related names say how they relate where the second one first appears (a site and the team that runs it, a product and its maker, a service and the tool it is built on), so the reader does not take them for one thing, or for two unrelated things.

Not for: defining what every reader of this document already knows.

## Open items

- One marker form for what is still open: `[TODO: what is open]`, unless the guide names another.
- None is left in what is sent. `doccheck.py check` reports `open-items` for `TODO`, `TBD`, `FIXME`, `XXX` and `要確認` outside code and comments.
- What stays open for the reader (a price not published yet, a decision of theirs) is not a marker: it is written as a fact, next to the item it is about ("price not announced as of 2026-12-12").

Not for: hiding a gap in the material. A claim that needs a fact you do not have goes back to step 3.

## Document metadata

- Which fields a document carries is up to the type: a cover (title, recipient, date, version, author) for a report or a proposal, article metadata (title, description, tags, publish date) for a blog article. Which values, and in what form, is up to the guide.

Not for: fields the delivery format already shows (a CMS that prints the author and date).

## Figure and table numbers

- Number figures and tables only when the text refers to them by number. Then every figure (or every table) is numbered, in order, with one label: `Figure 2`, or `図2`, as the guide sets.
- The caption starts with the label, the number and a colon or a period (`Figure 2: How requests flow today`, `図2：いまの流れ`). It is the line just above or below the image, table or code block, or a `<figcaption>` or `<caption>`. A number only in the alt text is not a caption: the page does not show it.
- Every number referred to has exactly one caption. `doccheck.py check` reports `xref-undefined` for a number referred to with no caption, and `xref-duplicate` for a number given by two captions.
- Refer by number and say what is there ("Figure 2 shows the four hand-offs"), so the reader need not go back to find out.

Not for: a short document with one or two figures that sit next to the text about them.

## Numbers, units and dates

- One notation per document for each kind of value: dates, thousands separators, decimal marks, units, currency, full-width or half-width digits. The values are chosen in the guide.
- A rate comes with its count: "12 of 40 (30%)", not "30%". Say what the whole is ("of the 40 staff", "of the tickets in March").
- Numbers measured under different conditions (another environment, another period) are not set side by side as if comparable; the condition is written next to each.
- The weak points of a number the argument rests on are stated next to it, so the reader does not take it as stronger than it is: a mean where a few large values pull it up (give the median too), an estimate whose method is not known ("vendor estimate, method not published"), a unit or a definition that changed partway through the series.

Not for: a notation the guide has not chosen yet. Pick one, use it throughout, and add it to the guide's Notation and layout.
