# Changelog

Changes to the writing plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are the `version` in plugin.json.

## [0.17.0] - 2027-01-02

### Added
- `social-post`, a skill that drafts a short public post (a single post, a thread, a quote post, a reply) from the user's material and returns the exact text and action for approval. It never posts. It says so when the material supports only a generic take (#287)
- `postcount.py`, which counts a post the way X does: a Japanese, Chinese or Korean character or an emoji is 2, a URL 23. A Japanese draft is over at about 140 characters (#287)
- `post_char_limit`, the plugin's first setting (default 280) (#287)

### Changed
- `doc-flow` names `social-post` where it says that short posts are out of its scope (#287)

## [0.16.0] - 2027-01-01

### Added
- A trial run of doc-flow without an approval: a `trial:` line in the outline. `approve` refuses such an outline, `check` fails `approval` as "unapproved trial" whatever approval line the file holds, and `skeleton` says so too. The gate itself is unchanged (#277)
- `doccheck.py check` reports `figure-file` for an image whose relative path names no file next to the document. It is a report, not a failure: the build may put the file there (#277)

### Changed
- A short blog article (`size: short`) gets one read of the full text and the sentence check in step 9: the `doc-review` run covers the argument row, and `critical-thinking` is not run on top of it (#277)
- The weight table of doc-review's layer 3 names, for a blog article, what the title, the headings and the conclusion claim, not only numbers and quotes, since a short article now gets one read (#277)
- `blog-article.md`, the trial-and-error log: after an opening scene, chapter 1 finishes the scene before the background, and the last chapter says what has happened since the change, or that it is not known yet (#277)

### Fixed
- `doccheck.py skeleton` prints the whole opening, its blockquotes included, instead of its first paragraph (#277)
- `doccheck.py` counts a planned figure only where the document shows it. Its name or caption in running text, in a link or in inline code no longer counts (#277)
- The commands in both skills work when the plugin's path has a space or a `$` in it (#277)
- `render.sh` at a width under 500 px lays the page out at that width instead of cutting the image off on the right (#277)
- `scan.py` skips YAML front matter, by the same rule as `doccheck.py` (#272)

## [0.15.1] - 2026-12-31

### Fixed
- `doccheck.py` reads YAML front matter (`---` on the first line, up to the next `---`) as metadata, not body. `skeleton` takes the title from its `title:` line when the document has no H1, and `check` no longer counts or reports anything inside it. Line numbers in reports are still those of the file (#270)

## [0.15.0] - 2026-12-30

### Added
- `blog-article.md` After publishing: copy the changes made in the platform's editor back to the source file, and record the published URL and date and mark the article as published, in the fields the project names. The final report of doc-flow (step 9) names these steps, since publishing comes after it. Whether they get done more often was not measured

## [0.14.0] - 2026-12-24

### Added
- A user-guide type, `references/user-guide.md`, for installation guides and operating manuals: what sends one back, the chapters in the order the reader works, what counts as a prerequisite, and what stays however rarely it is needed (warnings, what to do when a step fails). `doccheck.py` accepts `type: user-guide`. It is for writing: doc-review still reviews a manual as "other", because with this reference it proposed more cuts the owner did not want and found no more of the real ones. Whether it makes a manual better to write was not measured

### Changed
- doc-review runs unasked on any document that someone other than its writer decides or works from, inside the company too, not only for outside readers. A README, a spec, an issue, a PR, instructions for agents and notes to self are reviewed only when asked. How well the review works on internal documents was not measured
- Passages that assumed an outside reader now say so: internal words and circumstances (`layers.md`, Stance), internal quality work (`layers.md`, What is in it; `research-report.md`), internal URLs in an image and pages the reader cannot open (`elements.md`)
- doc-flow step 9: the sentence check is not run on a contract, and for a language other than Japanese it uses a sentence skill that is installed
- doc-flow step 9 runs doc-review on every such page the work changed, not only the one the outline is for, each in a new subagent when there is one. A review counts as run when its report exists
- doc-flow step 7: when a short `inform` document skips the argument read, the report says the body was not compared with the outline's argument, instead of naming a check that does not run for that shape
- The descriptions of both skills name manuals and parse as strict YAML; doc-review's opens with when to run it and names a page already out that is being edited

## [0.13.1] - 2026-12-22

### Changed
- doc-flow: the fallback for screenshot marks asks whether the installed `diagram` plugin has the reference, not which version it is.

## [0.13.0] - 2026-12-15

### Added
- `elements.md` Screenshots and clippings: embeds of a live slide or page (when one serves the reader better than a clipping, what stays in the text for when the frame does not show, checking that the site and the place of delivery allow it), and excerpts of sources set off from the writer's own figures the same way throughout a document. The outline's `## Clippings` list takes embeds, by their caption or the frame's URL
- `elements.md` Links: a pointer to another document is there because the reader needs that page for this question, not because both questions came up in the same meeting
- `elements.md` Citations and quotes: facts about the reader's own organization go no further than what was confirmed; `material.md` notes what each rests on
- doc-review looks for them: layer 2 (a pointer to another matter), layer 3 (facts about the reader), layer 8 (embeds, and excerpts told from own figures)

## [0.12.0] - 2026-12-14

### Added
- `elements.md` Screenshots and clippings: marks on a screenshot (numbers that are the step numbers of the text, a box on the control, a short callout), one mark style per document, before/after pairs with the same crop and size, and marks on a copy while the original stays the clipping. doc-flow step 4 points to the `diagram` plugin's `references/screenshots.md`; without that plugin it marks to `elements.md` and says so in the final report
- `elements.md`: a chapter opens by doing what it is there for, not by announcing it (the blog article's one sentence after the reader's problem stays allowed); a process with several steps and more than one actor or a branch, where the reader needs the order, gets a flow figure in every type
- doc-review layer 2: a chapter lead that only announces, and a section the document's own stated scope excludes; layer 8: a multi-actor or branching process told only in text, and marked screenshots

### Changed
- Sources: a source named in the sentence counts as attributed; the page, section or table is asked for only when the number decides something (`elements.md` Citations and quotes, doc-review layer 3)
- Case narratives and a chronological story stay prose in every type, not only blog articles; an overview table of cases only where the reader compares them on the same attributes (`elements.md` Tables, doc-review layer 7). Layer 7 no longer counts a before/after pair of screenshots as the whole drawn twice
- doc-review weight table: layer 8 is read for every blog article, not only one that has figures, so a how-to with no figure is still asked for its first-screen figure and its flow figure. doc-flow step 4 also covers a `diagram` older than 0.3.0, which lacks the screenshots reference

## [0.11.0] - 2026-12-14

### Added
- A slide type, `references/slides.md`, with kinds by purpose: a conference talk (may build to the conclusion; each slide reads on its own when the deck is shared), an internal decision deck (conclusion and the ask first), a client proposal deck (follows `proposal.md`) and training (steps and exercises). Chapters are the deck's sections, not single slides; the build goes to an installed slide-building skill, or the outline and slide text are delivered. doc-flow lists it as a type (`type: slides`), and doc-review reads it
- `elements.md` Sentences, for every type: who acts decides the voice (a person's deliberate action in the active voice, what the system does on its own in the passive); a word business documents rarely use gives way to the plain word, unless it is a term of the reader's field; a word that leaves the reader to guess (「適切に」, 「様々な」) gives way to what to do and how, and "important" comes with its reason. doc-flow step 5 always reads it; doc-review checks the voice in layer 5 and the words in layer 6
- `elements.md`: a chart may carry a claim line and a measured-what line above it; a figure's one-line caption says what to read from it when that is not obvious; emphasis only on what the reader should look at; partial or preliminary data drawn differently and labeled; the weak points of a number stated next to it; sources precise to the page or table, and a carrying claim backed by two independent sources where they agree; the main statement set apart from its supporting detail
- Type references (research report, proposal, blog article, slides): parallel items in the same frame, overview names kept in their chapters and summary, and a question at the end of a chapter that the next one answers, where the link is not obvious

### Changed
- doc-review: layer 3 asks about numbers that read stronger than they are and sources a reader cannot find the number in; layer 4 about parallel items in different frames (a closing question is allowed, never required); layer 5 about who acts; layer 6 about overview names that change, words a business document rarely uses (a term of the reader's field stays) and words that make the reader guess what to do; layer 8 about a figure whose point the reader would miss. Each is raised only when its absence costs the reader something. These word-level checks stay in doc-review because the sentence-layer plugin does not cover them
- doc-review: the two word checks do not apply to a contract (`contract.md` lists them under What not to flag); for a deck or another file without a Markdown source, `scan.py` runs on the extracted text, or the report says the scan did not run

## [0.10.1] - 2026-12-14

### Changed
- Blog articles: once the reader's problem or situation is stated (after a teaser or not), one sentence saying what the article covers or what the reader will get is allowed. An article that opens with that announcement, or spends more than that one sentence on it, is still a finding. `blog-article.md` (Body and Check) and `doc-review` layer 1 say the same

## [0.10.0] - 2026-12-14

### Changed
- Text-only kinds: each type's reference lists the kinds that are normally read as text (a written reply to a consultation, a short note or a periodic report built on tables; a decision memo, a policy proposal or position paper; an essay, a trial-and-error log told as a story), and the outline template, step 1 and the path for checking a finished document say to propose `figures: none (<reason>)` for them, so the user decides it at the gate. `figures-zero` still fails a document whose outline decided neither way. `proposal.md` gets the policy proposal or position paper as a kind
- Blog articles: a teaser opening (the result, a number, a scene, a question) is allowed when the reader's problem follows within two paragraphs after it; a table only where the reader compares or scans items with the same attributes, while a chronological story and case narratives stay prose; a figure within the first screen only for a how-to, a release explainer or a tool introduction. `doc-review` layers 1, 7 and 8 follow these
- Shape from the request: `argument-shapes.md` and `doc-review` (step 1 and layer 1) take the shape from the outline or the kind of request, not from the layout a draft has, so a reply to a consultation is `consult` (`compare` only when the reader named the options) and a layout of another shape is a finding. `consult` writes what the answer depends on as conditions, not as a chapter of questions to the reader, and layer 11 asks for that in reports (a periodic report's table of questions and a proposal's requests excepted)
- Names: `elements.md` Terms says a name claims no more than the thing is and related names say how they relate; `doc-review` layer 6 asks the writer about a name bigger than its thing and lists how related names relate

## [0.9.0] - 2026-12-12

### Added
- `size: short` in the outline, for a document of about two pages or less. Each type's reference has a Short documents section: such a document may skip step 7, the argument read; the gate, the structural check, the look at the rendered page and the check skills still run. The line is left out when the document asks for a decision that cannot be undone or was sent back before for its argument; that is the writer's judgment at the gate, not something `check` can tell. The final report names the steps skipped. A short outline needs a `conclusion anchor` (unless the shape is `inform`), so `check` can still compare the body's conclusion with the outline's when step 7 is skipped. The line takes part in the approval only when present, so outlines approved by 0.8.0 keep their approval
- Re-approval by diff: when the material changes the conclusion, the outline gets a line under the new Conclusion changes section (old conclusion, new conclusion, the evidence in `material.md`), and the gate shows that line with any `would change if` or chapter claim that changes along with it. A changed question, reader or scope still shows the whole outline
- Step 7 compares the body with the approved outline: the fresh reader also gives the conclusion's conditions, its certainty and what the body asks the reader to do, and a body that states the conclusion more strongly than the outline is a finding
- `doccheck.py check` reports `conclusion-strength` when the first prose paragraph with the conclusion anchor, in the first chapter where it appears (code and headings left out), drops a hedge the outline's conclusion has or adds a word of certainty it lacks (Japanese and English word lists, so a hedge word anywhere in that paragraph counts; later paragraphs are not read; a soft line break inside the anchor still matches), and when the anchor is only in a heading, so nothing was compared

## [0.8.0] - 2026-12-12

### Added
- `doc-review`, a second skill: reviews a finished document for outside readers and its figures above the sentence. It keeps no writing rules of its own; it reads doc-flow's type references, `elements.md` and `argument-shapes.md`, and adds the order of the review, a question per layer for eleven layers weighted per type (`references/layers.md`), the report (at most about seven things to fix before sending, the rest apart, questions for the writer, what was not looked at) and notes for contracts, the one type doc-flow does not write (`references/contract.md`). The sentence layer goes to `natural-japanese`; when it is missing the report says "sentence layer not checked" with the install commands
- `doc-review/scripts/scan.py`: findings for option labels from more than one series, references by item number and figures with no icon; info on chapters with labels and amounts, references by chapter number, words that depend on the number of options and figures with much the same text. Japanese and English patterns; a contract (three or more article headings) gets no label or reference findings. Code blocks (backtick or tilde fences, closed by the same character at least as long) and HTML comments, multi-line ones too, are not part of the document; a figure is counted only where the reader sees it
- `doc-review/scripts/render.sh`: renders an HTML page, or a part of it, to an image with headless Chrome or Chromium, to look at figures at full size. A part keeps the viewport of the whole render (a 6th argument when it was not 4000 px tall), so parts sized in vh stay in place. It fails when the browser made no image, rather than leaving an older image at the output path; `CHROME` names a browser outside the usual places
- `elements.md`: refer to another section by what it says, not by a bare number (a contract excepted); a component diagram that names services or products shows their official icons
- `research-report.md`: Periodic reports, for a progress or status report read against the last one
- Tests for `scan.py` on synthetic specimens (an invented carrier and product)

### Changed
- doc-flow step 9 calls `doc-review` for the layer above the sentence; that layer is no longer reported as not checked. Step 8 points at `render.sh`. A request for a review only goes to `doc-review`

## [0.7.0] - 2026-12-12

### Added
- A user-level guide, `~/.claude/writing/writing-guide.md`, for what the user promotes for all of their projects. Steps 1, 4 and 5 read it after the project's guide (in steps 4 and 5, its Notation and layout section and its `elements` lessons); the project's guide wins when they disagree. It is created from `templates/writing-guide.md` the first time something is promoted to it, and uninstalling the plugin leaves it
- `templates/writing-guide.md`: a Types and shapes section, a `### other (<name>)` block per type or shape kept in a guide
- `doccheck.py gaps` prints `promoted before: <date> to <scope>` under a candidate that was promoted before and kept coming back

### Changed
- Promotion is offered at the end of the work, after step 9's report, or when the user asks to review the gap log; no longer at step 1. The user picks the scope for each candidate: this project (its `writing-guide.md`), all of the user's projects (the user's guide) or every user (a PR to this repository, with names removed and the diff read for anything else that identifies the user or a client). When nobody can answer, the candidates go in the report and nothing is promoted
- The count surfaces candidates and does not decide: `doccheck.py gaps` prints `candidate` lines where it printed `promote`. Repeats from one client may stay in that project; one serious case may be promoted with no candidate line
- `doccheck.py gap done` requires `--to <project|user|public>` and records it in the entry as `promoted_to`

## [0.6.0] - 2026-12-12

### Added
- `references/elements.md`: the form of each element wherever it appears, for every document type: headings, paragraphs and emphasis, lists, tables, figures, data charts, screenshots and clippings, code and commands, citations and quotes, links, terms and abbreviations, open items, document metadata, figure and table numbers, and numbers, units and dates. Each element has its rules and when not to use it. Steps 4 and 5 read it. When the guide, the type's reference and `elements.md` disagree, the guide wins, then the type's reference
- SKILL.md step 8, "Look at it as the reader will": open the deliverable the way the reader receives it (the built HTML, the PDF, the CMS preview) and look at every figure, table and screenshot at full size; when it cannot be opened, report "not visually checked". The check skills move to step 9 and the send-back to step 10
- Steps 4 and 5 also read the guide's Notation and layout section and its lessons scoped to `elements`. Step 4 hands a chart of data to a chart skill when one is installed; otherwise the chart is made from the data with a plotting library, or the numbers go in a table and the report says so. A chart is never drawn by hand
- `doccheck.py check` reports, only when there is a finding: `heading-skip` (a heading level skipped), `open-items` (`TODO`, `TBD`, `FIXME`, `XXX` or `要確認` outside code and comments) and `xref-undefined` / `xref-duplicate` (a figure or table number referred to with no caption, or given by two captions; a caption is a `<figcaption>` or `<caption>`, or a line next to the image, table or code block that starts with the label, the number and a colon or a period; alt text is not a caption)
- `templates/writing-guide.md`: a Notation and layout section for the values a project chooses (dates, numbers, units, figure labels, the open-item marker, cover or article metadata, emoji, terms). Lessons may be scoped to `elements`
- `gap add --scope elements` logs a lesson about the form of one element; Promote puts it into `elements.md`

### Changed
- Rules about the form of an element moved out of the type references into `elements.md`, with a pointer left where they were: the sentences before a screenshot and alt text not counting as them (`proposal.md`, `blog-article.md`), one-line figure captions and one or two items per table cell (`proposal.md`), tables for what the reader compares (`research-report.md`), a clipping's source and date (SKILL.md step 4, `research-report.md`, `blog-article.md`), a paragraph's one point, a number's source and an error message as printed (`blog-article.md`). How much of an element a type has, and where, stays in the type
- `elements` is not a document type: `type: elements` fails `outline`
- `references/proposal.md`: the chapter table is the default set for a new proposal, not a fixed order. The chapters follow the chosen shape's order, and chapters may be added. Proposal kinds, picked first like a blog article's: a new proposal, a re-proposal after a rejection (opens with what changed and why), an answer to a given table of contents (the client's chapters and order win, each given the role of the default chapter it stands for) and a one- or two-page decision memo

## [0.5.0] - 2026-12-12

### Added
- `references/blog-article.md`: the document type for a long-form public article (a tech blog post, an essay, a how-to, a release explainer, a trial-and-error log, an introduction to your own tool, a know-how roundup), picked with `type: blog-article`. The narrator is decided before the outline (whose name the article is published under; the voice from the user's own voice file or skill or the guide's Voice section; nothing written for a named person who did not say it). A three-line plan per chapter for articles of three or more chapters (the reader's problem in the chapter's claim, the real source in the Clippings list or `material.md`, how it is shown in the Figures list or `material.md`). Articles built on the writer's work run from the reader's problem to what was done, what happened, and the current way. A skeleton per kind with its shape, chapter roles and conclusion chapter; page rules; and a preflight list. Adapted from [minorun365/minorun-blog-skill](https://github.com/minorun365/minorun-blog-skill) (Apache-2.0)
- `THIRD-PARTY-NOTICES.md`: the upstream NOTICE, verbatim, and the Apache License 2.0 text for the adapted reference
- `argument-shapes.md`: the `argue` shape (state a claim and defend it), for essays: the problem, the claim early, how it works, the strongest objection, what it changes. `examples.md` has a pair for it
- `templates/outline.md`: an optional `narrator:` line, not part of the approval hash. `templates/writing-guide.md`: a Voice section
- `doc-flow` triggers on blog and technical article requests (「ブログ記事を書いて」「技術記事を書いて」「記事にまとめて」), and is not for social posts

### Changed
- SKILL.md step 6: go through the type reference's Check section, when it has one. Step 9 names who sends an article back

## [0.4.0] - 2026-12-12

### Added
- `type` and `shape` take `other (<name>)` for a document no reference covers yet; `<name>` is lowercase English words joined by `-`, the form a promoted reference file or shape heading takes. Such an outline is approved and checked like the others, with no shape-specific checks, and the final report says no reference covers it
- A gap log, `doc-flow/gaps.jsonl` in the plugin's data directory (`~/.claude/state/writing/doc-flow/` when a command runs without it). `doccheck.py approve` adds one line per `other (<name>)` (date, type or shape, name, the outline's question line; approving the same document again adds nothing), and step 9 adds each general lesson scoped to a document type or to all documents with `doccheck.py gap add --kind lesson`. Uninstalling the plugin from the last place it is installed deletes the log unless `--keep-data` is passed
- `doccheck.py gaps` lists open types, shapes and lessons and prints a `promote` line once one of them reaches 3; step 1 runs it and offers to promote. `doccheck.py gap done` marks entries promoted so they stop counting
- SKILL.md "Promote": with the user's yes, draft a new reference, a new shape or a lesson into the matching reference, remove every name, and open a PR to this repository

### Changed
- **Breaking:** `doccheck.py` now checks `type`: it must name a file in `references/` (other than `argument-shapes.md` and `examples.md`) or be `other (<name>)`. An outline with any other type fails `outline`, including an already approved one; change its `type` and approve it again. Known shapes are read from the `## <name>:` headings of `argument-shapes.md`
- An unknown `shape` still fails, and the message now names `other (<name>)`

### Fixed
- `skeleton` keeps a table that opens a chapter, so a proposal's "what we want to confirm" table reaches the argument read without `--full`
- `check` treats a table written without outer pipes as a table: `prose-chars` no longer counts its rows as prose, and `tables` counts it. `references/proposal.md` drops the two workarounds

## [0.3.0] - 2026-12-12

### Added
- `references/proposal.md`: the document type for a proposal that asks the reader to decide. Figures and tables carry it and each chapter's prose is its one-sentence point plus at most one or two sentences (a table cell holds one or two items); the usual chapter flow from background and problem to what we ask of you, with options compared side by side including running cost; phases as tables inside one chapter, not chapters; specs kept as a "category / item / spec" table and detailed architecture moved to an appendix, not deleted; one or two sentences above each screenshot; one-line figure notes; a "what we want to confirm" table only for items with options given; no PoC findings in the proposal; prose lines and characters counted before and after a rewrite. Picked with `type: proposal` in the outline
- `argument-shapes.md`: readers with no standard of their own. Do not ask them to choose; lay out the common options, recommend one with the reason and say what you need from them; when there is a prototype or a demo, build it on the recommendation and show it; ask only for facts of how they work today (in `inform`, those become conditions). The outline's `reader:` line records it

### Changed
- `research-report.md`: one consultation per document; two questions from the same meeting get two documents
- `doc-flow` now triggers on proposal requests, and step 1 reads the reference named by the outline's `type`

## [0.2.0] - 2026-12-11

### Changed
- **Breaking:** the per-project file that `doc-flow` reads and offers to create is now `writing-guide.md` (was `writing-playbook.md`), from `templates/writing-guide.md`. The old name is not read and there is no fallback: rename the file in your project. The outline field `playbook:` is now `guide:`, so `doccheck.py` fails an outline that still has `playbook:`. Sections Lessons, Readers and Examples are unchanged

## [0.1.0] - 2026-12-10

### Added
- `doc-flow` skill: the flow and the gates for writing a document for outside readers, starting with research reports. Nine steps: an outline from the question, the reader, the scope and a provisional conclusion with what would change it, built on a primary argument shape and the playbook lines that apply; a gate the user approves, which stops only when nobody can answer; material per chapter claim, kept when its conditions hold for the reader's, with discarded counter-evidence reported and a path back to the gate when the material changes the argument; figures and source clippings planned per chapter claim; the body; a structural check; an argument read by a fresh subagent on another model, given the skeleton, one or two full chapters and the reader's assumptions; the installed check skills (above the sentence, argument, sentence polishing); and each lesson from a send-back recorded as a scoped playbook line, then a return to the step its reason points to. A layer with no check skill installed is reported as not checked
- `scripts/doccheck.py`: `approve` records the approval with a hash of the argument fields only; `check` fails on a missing or stale approval, a missing or malformed outline field, zero figures and clippings (unless the approved outline says `figures: none (<reason>)`), and chapters that differ in number or order, and reports heading wording, planned figures not found, where the conclusion phrase appears, changes after approval, prose length, tables, headings and figures; `skeleton` prints the argument skeleton for the fresh reader, with `--full N` for whole chapters. Both read the document as it renders: HTML comments outside code blocks are skipped, except a one-line include line `<!-- name: file -->`, and images and `mermaid` blocks inside code blocks are not counted as figures
- References: `research-report.md`, `argument-shapes.md` (consult, compare, problem-target, inform, and chapter roles) and `examples.md`; templates for the outline and the playbook
