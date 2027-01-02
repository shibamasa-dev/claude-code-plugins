# writing

English | [日本語](README.ja.md)

Skills for writing documents for outside readers, for reviewing any document others decide or work from, and for drafting short public posts.

## Install

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install writing@shibamasa-plugins
```

## Skills

| Skill | Use it for |
|---|---|
| `doc-flow` | Writing a document someone outside the team will read: a research report or a proposal for a client, a user guide (an installation guide, an operating manual), a long-form public article (a tech blog post, an essay, a how-to; for a short post use `social-post`), or a slide deck (a conference talk, a decision deck, a client proposal deck, training). It owns the order of the work and the gates, and leaves sentence and layout checks to the check skills you have installed |
| `doc-review` | Reviewing a finished document that someone other than its writer will decide or work from, inside the company or outside (a report, a proposal, a cost or architecture explainer, an installation guide or operating manual, a contract, a blog article, a slide deck) and its figures, above the sentence, against the same references `doc-flow` writes with. doc-flow's step 9 calls it; use it on its own for a document written by hand, by someone else, by another skill or before doc-flow, and for a page already out that is being edited. It starts unasked for these; for a README, a spec, an issue, a PR, instructions for agents or notes to self, only when you ask |
| `social-post` | Drafting a short public post from your material: a single post, a thread, a quote post or a reply, on X or a similar network. It returns the exact text and the action for your approval and never posts. When the material supports only a generic take, it says so and asks for what is missing |

`doc-flow` runs ten steps:

1. **Outline** from the document type's reference, the shapes (`consult`, `compare`, `problem-target`, `argue`, `inform`; one primary shape) and the lines that apply in the project's `writing-guide.md` and in your own guide for all of your projects: the question, the reader, what they do after reading, the scope, a provisional conclusion and what would change it, a role and claim per chapter, the figures and source clippings with the chapter each supports, or `figures: none (<reason>)` for a kind its type's reference lists as normally text only (a written reply to a consultation, a policy proposal, an essay), decided at the gate. A document of about two pages or less may say `size: short`; its type's reference says which steps it may skip (step 7)
2. **Gate**: you approve the outline. It stops only when nobody can answer, and then reports the outline's path. To try the flow without approving anything, ask for a trial run: the outline carries a `trial:` line, `doccheck.py` calls it an unapproved trial to the end, and the document is not sent
3. **Material** per chapter claim. Material is kept when its conditions hold for the reader's; discarded counter-evidence is noted and reported. Material that changes the conclusion goes back to the gate as a diff only: the old and new conclusion, the evidence that moved it, and any `would change if` or chapter claim that changes with it, which you approve without the whole outline being redone. A changed question, reader or scope still shows the whole outline
4. **Figures and clippings** from the planned lists, in the form `references/elements.md` gives (figures drawn with the `diagram` plugin when installed; a chart of data made by a chart skill or from the data, never by hand)
5. **Body** to the approved outline, each element (headings, tables, code, links, terms) in the form `elements.md` gives, with who acts deciding the voice (a person's deliberate action active, the system's own step passive) in every type. A slide deck is handed to a slide-building skill when one is installed; otherwise the outline and slide text are delivered
6. **Structural check** with `doccheck.py`
7. **Argument read**: a fresh subagent on another model gets the skeleton with the whole opening, one or two chapters in full and the reader's assumptions, but not the conclusion. A mismatch is diagnosed as the body's writing or the outline's argument. The reader also says what conditions, certainty and request the body gives the conclusion; a body that states it more strongly than the approved outline is reported. A `size: short` document may skip this step, and the report says so
8. **Look at it as the reader will**: open the deliverable the way the reader receives it (the built HTML, the PDF, the CMS preview) and look at every figure, table and screenshot; when it cannot be opened, it is reported as not visually checked
9. **Check skills**: above the sentence, on every page the work changed that others decide or work from, inside the company or outside (each in a new subagent when there is one); then the argument line by line, then sentence polishing. For a short blog article (`size: short`) one read of the full text covers the first two; after the report, the cases that keep coming back are offered for promotion
10. **Send-back**: each lesson becomes a guide line with its scope, the reader's words kept apart; then back to the step the reason points to

### Rules per element

`references/elements.md` says how each element is written, whatever the document type: headings, paragraphs and emphasis, sentences (who acts decides the voice; plain, concrete words), lists, tables, figures, data charts (a claim line and a measured-what line above, partial data drawn apart), screenshots, clippings and embeds, code and commands, citations and quotes, links, terms and abbreviations, open items, document metadata, figure and table numbers, and numbers, units and dates. Each element has its rules and when not to use it. The type's reference says whether a type needs an element, how much of it and where; the project's `writing-guide.md` holds the values a project chooses (date format, figure labels, cover fields, terms) under Notation and layout. When they disagree, the project's guide wins, then your own guide, then the type's reference, then `elements.md`.

### social-post

- What a post must give its reader: how something works, what it costs, what follows from it, a rule to apply, or a disagreement with its reason. A notice (a date, an outage, a release) needs only the fact
- The voice comes from the same places as an article's: your own voice file or skill, or `## Voice` in `writing-guide.md`. With none, it writes plainly and says so
- `postcount.py` counts each post [the way X does](https://docs.x.com/fundamentals/counting-characters), so a Japanese draft is stopped at about 140 characters, not 280
- The sentences go to the same skill as in the table below; when it is not installed, they are reported as not checked

### Cases the references do not cover yet

When no reference fits the document, the outline says `type: other (<name>)` or `shape: other (<name>)` instead of forcing it into a listed one (`<name>` is a short English name in lowercase, words joined by `-`, as a reference file would be named); such an outline is approved and checked like the others. Approving it adds a line to a gap log, and so does each general lesson from a send-back (scoped to a document type, to the form of an element, or to all documents, never to one reader). At the end of the work, after the final report, or when you ask to review the log, `doc-flow` reads it with `doccheck.py gaps`. A type, a shape or the same lesson that has come up three times is listed as a candidate; the count does not decide (repeats from one client may be that client's rule, and one serious case may be promoted on its own). For each one you pick where it goes, or nowhere:

| Scope | Where it goes |
|---|---|
| This project | the project's `writing-guide.md` |
| All of your projects | your own guide, `~/.claude/writing/writing-guide.md`, made from the same template the first time |
| Every user | the plugin's references, through a PR to this repository with every name removed and the diff read for anything else that identifies you or a client |

Nothing is promoted without your yes, and nothing is offered at the start of a document. Promoted entries stop counting; one that keeps coming back after it went into a guide is listed again with the scope it went to; when the guide of that scope here already has it, only a wider scope is offered.

### What the structural check fails on

| Fail | When |
|---|---|
| `approval` | the outline has no approval, it carries a `trial:` line, or its argument changed after the approval (shape, question, reader, after reading, scope, conclusion, what would change it, `figures: none`, `size: short`, a chapter's role or claim, the number of chapters) |
| `outline` | the outline misses a field or has a malformed one |
| `figures-zero` | the document has no figure or source clipping, and the approved outline does not say `figures: none (<reason>)` |
| `chapters` | the document has another number of H2 chapters than the outline, or has them in another order |

Everything else is reported, not judged: a heading worded differently from the outline, a planned figure the document does not show (`figure-list`), an image whose relative path names no file next to the document (`figure-file`; the build may put it there), where the conclusion phrase first appears, the first prose paragraph with the conclusion phrase, in the first chapter where it appears, when it drops a hedge the outline's conclusion has or adds a word of certainty, by word lists, so a hedge word anywhere in that paragraph counts even when it is about something else, later paragraphs not read (`conclusion-strength`), the changes noted after approval, prose length, tables, headings and figures. Three reports come from `elements.md` and appear only when there is a finding: `heading-skip` (a heading level skipped), `open-items` (an open-item marker left in) and `xref-undefined` / `xref-duplicate` (a figure or table number referred to with no caption, or given by two captions). Heading wording and figures can change without a new approval; they are noted in the outline and named in the final report. Adding or dropping `figures: none` does need a new approval. A planned figure is found by the string the outline gives for it (an image path, the file name in an include line, a caption, an embed's URL), where the document shows it: in an image, an HTML tag such as `<img>` or `<iframe>`, an include line, a platform's embed line, or a caption next to a figure, a table, a code block or a quoted excerpt. The string in running text, in a link or in code does not count. When none of the planned ones is found, Markdown images, `<img>`, `<svg>`, `<figure>` and `mermaid` blocks are counted.

### doc-review

`doc-review` keeps no writing rules of its own: it reads `doc-flow`'s type references, `elements.md` and `argument-shapes.md`, so the writer and the reviewer go by the same text, and every finding names the rule it rests on. What it adds is the order of the review, a question per layer and the report.

1. **Type**: who reads it and what they do after reading; then the type's reference (a contract has its own notes in `doc-review`, because several usual rules turn into errors there)
2. **Scan**: `scan.py` finds option labels from more than one series, references by item number ("see 5.1, items 2 and 3") and figures without icons, and points at chapters where labels and amounts appear, words that depend on the number of options and figures with much the same text. Its patterns cover Japanese and English. A contract (three or more article headings) gets no label or reference findings
3. **Layers**: eleven layers from the reader and purpose down to stance toward the reader, weighted per type
4. **Figures**: the built page is rendered with `render.sh` (headless Chrome or Chromium) and each figure looked at at full size; a figure that could not be rendered is reported as not looked at
5. **Sentences**: three word-level checks stay in `doc-review` because the sentence-layer plugin does not cover them: who acts decides the voice (layer 5), and words that make the reader stop or guess (layer 6). The rest is handed to `natural-japanese` for Japanese; when it is missing, the report says "sentence layer not checked" with the install commands. When doc-flow called it, doc-flow runs the sentence skills itself
6. **Report**: at most about seven things to fix before sending, the rest apart, questions for the writer, and what was not looked at

### Check skills it calls

| Layer | Skill, when installed |
|---|---|
| Above the sentence | `doc-review` from this plugin (always there) |
| Sources | any source-collection skill you have |
| Argument, line by line | `critical-thinking` from [coji/natural-japanese](https://github.com/coji/natural-japanese) |
| Sentence level (Japanese) | `natural-japanese` from the same plugin |
| Figures, marked screenshots | `diagram:typed-diagram`, `diagram:one-page-diagram` from this marketplace (without it, screenshots are marked to `elements.md` and the report says so) |
| Charts of data | any chart or data-visualization skill you have |

A layer with no skill installed is reported as not checked.

The article kinds, the per-section plan and the page rules in `references/blog-article.md`, and three rules in `references/elements.md`, are adapted from [minorun365/minorun-blog-skill](https://github.com/minorun365/minorun-blog-skill) (Apache-2.0). Its NOTICE and the license text are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Configuration

No hooks, and one setting:

| Key | Default | Meaning |
|---|---|---|
| `post_char_limit` | `280` | The longest post `social-post` lets through, as X counts it: a Latin letter is 1, a Japanese, Chinese or Korean character or an emoji 2, a URL 23. Raise it only for an account that [can write longer posts](https://help.x.com/en/using-x/x-premium) (up to 25,000) |

### Where files go

| What | Where |
|---|---|
| The document | where you keep it |
| A post's draft, while it is counted | the session scratchpad. The text you approve is in the conversation |
| `writing-guide.md` (scoped lessons, notation and layout values, reader assumptions, an article's voice, real before/after pairs) | the folder that holds your documents; the nearest one up to the repo root is used. Commit it with the documents |
| Your own guide, `~/.claude/writing/writing-guide.md` (what you promoted for all of your projects; the same sections as a project guide except Readers) | always this path, created the first time you promote something to it. It is your document, not plugin data: uninstalling the plugin leaves it |
| `outline.md`, `material.md`, `argument-read.md` | `.context/writing/<document name>/` in the document's repo (`.context/` is added to `.git/info/exclude`). Outside a git repo, next to the document as `<document name>.outline.md` and so on |
| The gap log, `gaps.jsonl` (dates, type and shape names, each outline's question line, general lessons with their scope) | `doc-flow/` in the plugin's data directory (`~/.claude/plugins/data/<id>/`), or `~/.claude/state/writing/doc-flow/` when a command runs without that directory. Uninstalling the plugin from the last place it is installed deletes the data directory and the log with it, unless you pass `--keep-data`; a log under `~/.claude/state/` is not touched |

## Limitations

- `doc-review` is meant to start before a document goes out without being asked, and that depends on Claude seeing its description. With many skills installed, Claude Code [drops the descriptions of the skills you use least](https://code.claude.com/docs/en/skills#skill-descriptions-are-cut-short) and lists only their names; then ask for the review yourself, or raise `skillListingBudgetFraction` in your settings. The plugin has no hook that reminds you: it cannot tell which of the pages and files you publish others decide or work from
- The checks come from documents for outside readers. How well the review works on documents for readers inside the company was not measured
- Document types: research reports (`references/research-report.md`), proposals (`references/proposal.md`), user guides (`references/user-guide.md`: installation guides and operating manuals; used for writing only, `doc-review` reviews them without a type reference), blog articles (`references/blog-article.md`) and slide decks (`references/slides.md`), picked by the outline's `type`. Short public posts are not a document type; `social-post` drafts them. Any other type or shape is written as `other (<name>)` and gets no type- or shape-specific guidance until it is promoted
- The gap log counts only identical lessons (after normalizing width, case and spacing and dropping a closing period; other symbols count); lessons worded differently are compared by Claude when it reads the log. A document is recognized by its question line only, so one whose question changes before it is approved again is counted twice
- `social-post` is for writing from material, not for only shortening a text you wrote: in a blind trial on ten made-up requests (two judges) its replies were mostly preferred when it wrote from notes, and Claude without it was preferred when it cut a finished draft to fit. The trial was small, most margins were slight, and both kept to the limit every time
- `postcount.py` knows X's rules only; for another network `social-post` looks up the limit and says the script did not check it. Where it cannot tell whether X makes a link of something (a name such as `Node.js`, a URL under a rare or made-up top-level domain), it takes the larger count and names the text. A URL with non-ASCII letters in it also counts more than on X. An emoji combination that does not exist as one emoji (a cat with a skin tone) counts as 2, less than on X. X does not say whether a post over 280 is weighted the same way; the script assumes it is
- `doccheck.py` reads Markdown. A document built into HTML is checked from its Markdown source
- `scan.py` reads Markdown or text. Its patterns are for Japanese and English documents; a figure is read only when the document includes it as an HTML or SVG file. Whether a name is the reader's word, whether a statement has a source and whether two figures can be told apart are judgment, asked by the layer questions
- HTML comments outside code blocks are skipped, so headings and images inside them do not count, and nor do images or `mermaid` blocks shown inside a code block. The one exception is an include line, a one-line `<!-- name: file -->`
- `open-items` looks for `TODO`, `TBD`, `FIXME`, `XXX` and `要確認` only; a marker the guide names instead is not found. Figure and table numbers are read from the labels `Figure`, `Fig.`, `Table`, `図` and `表`, and a caption only in the form `elements.md` gives (a line next to the figure or table that starts with the label, the number and a colon or a period, or a `<figcaption>` or `<caption>`; not alt text); a reference to another document's figure ("Table 2-8 of the datasheet") is reported too, and a number followed by a counter (`表 3 件`) is read as a count, not a reference
- Whether material holds for the reader, whether a paragraph leaves a hole when deleted, and whether a chapter builds toward the conclusion are judgment; the script does not check them

## Requirements

- Python 3.9 or later (standard library only)
- For `doc-review`'s `render.sh`: Google Chrome or Chromium. Without it, figures in HTML are reported as not looked at

## Tests

```bash
bash plugins/writing/tests/run-all.sh
```
