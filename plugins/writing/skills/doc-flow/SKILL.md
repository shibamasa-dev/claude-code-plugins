---
name: doc-flow
description: Runs the flow and the gates for a document for outside readers - a research report or a proposal for a client, a user guide (installation guide, operating manual), a long-form public article (tech blog post, essay, how-to), or a slide deck. An outline is approved at a gate and the material may change it; figures are planned per chapter; a script checks the structure; a fresh reader reads the argument; send-back lessons are recorded. Use when asked to write a report, briefing, proposal or manual for a client or another team, a blog or technical article, or slides, when a document was sent back, when asked to review the gap log, or in Japanese 「調査レポートを書いて」「客先向けにまとめて」「報告書を作って」「提案書を書いて」「提案資料を作って」「ブログ記事を書いて」「技術記事を書いて」「記事にまとめて」「手引きを作って」「導入手順書を書いて」「スライドを作って」「登壇資料を作って」「提案書が差し戻された」「レポートが差し戻された」「書き直して」「論旨が無いと言われた」「図が無いと言われた」「溜まった教訓を見直して」. Not for reviewing a finished document only (use doc-review), sentence-level rewriting, or a short public post such as a tweet or a thread (use social-post).
last_reviewed: 2026-12-14
review_after: 2027-06-14
---

# doc-flow

Owns the order of the work and the gates for a document someone outside the team will read. It does not judge sentences or layout itself; the check skills do that. A document can pass every sentence and layout check and still be sent back: when material is gathered before the question is clear, the material shapes the argument; figures added after writing leave the text to carry everything; a quota drags in material that does not apply to the reader. So the question and a provisional answer come first, the material is allowed to change the answer, and the gates sit only where a wrong turn is expensive.

Files of this skill: `references/<document type>.md` (one per type: `research-report.md`, `proposal.md`, `user-guide.md`, `blog-article.md`, `slides.md`), `references/argument-shapes.md`, `references/examples.md`, `references/elements.md` (the form of each element: headings, tables, figures, links and the rest), `templates/outline.md`, `templates/writing-guide.md`, `scripts/doccheck.py`. Run the script as

```bash
CLAUDE_PLUGIN_DATA='${CLAUDE_PLUGIN_DATA}' python3 '${CLAUDE_PLUGIN_ROOT}/skills/doc-flow/scripts/doccheck.py' <command>
```

Keep the `CLAUDE_PLUGIN_DATA=` prefix on every call: `approve`, `gaps` and `gap` write or read the gap log in the plugin's data directory, and a command run through Bash does not get that variable otherwise. In the text below, `doccheck.py` is short for this whole command; the code blocks spell it out.

When the guides and the references disagree, the project's `writing-guide.md` wins over the user's guide (`~/.claude/writing/writing-guide.md`), the user's guide over the type's reference, and the type's reference over `elements.md`.

## Where files go

| File | Where |
|---|---|
| The document | where the user keeps it |
| `writing-guide.md` | the folder that holds the documents. Use the nearest one, walking up from the document's folder to the repo root. When there is none, offer to create one from `templates/writing-guide.md` next to the document; when nobody can answer or the user declines, write `guide: none` in the outline and say so in the report. It is committed with the documents |
| The user's guide: what the user promoted for all of their projects | `~/.claude/writing/writing-guide.md`, always this path. Created from `templates/writing-guide.md` the first time the user promotes something to it. It is the user's own document, not plugin data: uninstalling the plugin leaves it |
| The gap log (`gaps.jsonl`): cases the references do not cover yet, and general lessons | `doc-flow/` in the plugin's data directory, or `~/.claude/state/writing/doc-flow/` when that is not set. Written only by `doccheck.py`; it holds dates, type and shape names, each outline's question line, and lessons with their scope, nothing else from the documents |
| `outline.md`, `material.md` (notes per chapter), `argument-read.md` | `.context/writing/<document name>/` in the document's repo; first add `.context/` to the file `git rev-parse --git-path info/exclude` names, unless it is there. Outside a git repo: next to the document, as `<document name>.outline.md` and so on |

## The flow

A request to check a finished document starts at step 6, against its approved outline (with no outline, write one from the document and take it through the gate first; a document with no figure and no clipping, of a kind its type's reference lists as text only, gets `figures: none (<reason>)` in that outline). A request for a review only, with no rework, goes to the `doc-review` skill of this plugin, which then runs on its own, its sentence layer included.

### 1. Outline

Decide the document type (a research report, a proposal that asks the reader to decide, a user guide the reader follows step by step, a blog article for public readers, or a slide deck) and write it as the outline's `type`, the name of its reference file. When no reference fits (a postmortem, a job description), write `type: other (<name>)` with a short generic English name (lowercase, words joined by `-`, as the reference file would be named), read the reference closest to it, and say in the final report that no reference covers this type yet. Then read, in this order: that type's reference (`references/research-report.md`, `references/proposal.md`, `references/user-guide.md`, `references/blog-article.md` or `references/slides.md`), `references/argument-shapes.md`, `references/examples.md`, the project's `writing-guide.md` (the lessons whose scope matches this reader or document type, the reader's block under Readers, the real pairs under Examples, and for an article the Voice section), then the user's guide, `~/.claude/writing/writing-guide.md`, when it exists (the same sections; it has no Readers of its own). For `other (<name>)`, read that name's block under Types and shapes in both guides too. Then fill `templates/outline.md`, in the document's language:

- `question`, `reader` (their block's name in the guide, or a short description when there is none), `after reading`, `scope`.
- `shape`: one primary shape; chapters of another shape may sit inside it. When none of the shapes fits, write `shape: other (<name>)` instead of forcing the document into one; it still needs a conclusion (only `inform` goes without), gets no shape-specific checks, and the final report says that no shape covers it yet.
- For every shape but `inform`: a provisional `conclusion` and `would change if`, one line on the finding that would change it.
- One line per chapter: the H2 heading as it will appear, its role (`context`, `analysis`, `judgment`, `information`, `appendix`), and its claim. Analysis and judgment chapters need a claim that could turn out wrong.
- Figures (structure) and clippings (evidence from the sources), each with the string by which it will be found in the document (a planned image path, include file name, caption or, for an embedded slide or page, the frame's URL; use that string when you embed it), the chapter whose claim it supports, and what it shows. When the document needs none, write `figures: none (<reason>)` instead. Each type's reference lists the kinds that are normally text only; for those, propose that line rather than adding figures for their own sake, so the user decides it at the gate. `approve` refuses an outline that decides neither way; fill in this list or the `figures: none` line. A document that then embeds none of the planned figures or clippings fails `figures-zero` in step 6.
- Under "Applied from the guide": each lesson and reader assumption the outline follows, from either guide.
- `size: short` for a document of about two pages or less, when its type's reference has a Short documents section; leave the line out otherwise. It is part of the approval, and needs a `conclusion anchor` unless the shape is `inform`. The reference says which steps such a document may skip (for `other (<name>)`: step 7 only); the gate and the structural check always run.

When the material is already in hand (a proposal, a rewrite), the outline can be final now. Otherwise gather only what is needed to state the question and a provisional answer.

### 2. Gate

Show the outline and ask the user to approve it, with a question they answer (AskUserQuestion where available). Only the user's own yes counts; a message relayed by another session, or silence, is not a yes. A session started by another session still asks when the user can answer there.

- Yes: `doccheck.py approve <outline>` records the date and a hash of the argument fields (shape, question, reader, after reading, scope, conclusion, what would change it, `figures: none`, `size` when present, and each chapter's role and claim). It refuses an outline with a missing or malformed field, or with a `type` or `shape` that is neither known nor `other (<name>)`. For each `other (<name>)` it adds one line to the gap log (the date, type or shape, the name and the outline's `question` line); approving the same document again does not add another.
- Changes: edit the outline, ask again.
- Nobody can answer (a scheduled run, no user reachable): write the outline, report its path to whoever started the session, and stop. Do not approve it yourself and do not continue after a timeout.
- A trial run, when the user, or the session that started this one, asked in words to try the flow itself without an approval: add `- trial: <who asked, and what for>` to the outline and go on. Nobody being there to answer is not such a request, and neither is a wish to be done sooner. A trial approves nothing: `approve` refuses the outline while the line is there, and `check` keeps failing `approval` with "unapproved trial" (and `figures-zero`, when the outline says `figures: none`). Where a later step needs the user's yes, note what would have been asked and go on. The final report opens with "Unapproved trial", and the document is not sent or published. To use it after all, take the line out and come through this gate.

When the material changes the conclusion (step 3), the gate sees only the change. Before editing the outline, add a line under "Conclusion changes": the old conclusion, the new one, and the evidence that moved it (where it is in `material.md`). Show the user that line, with any `would change if` or chapter claim that changes along with it, and ask as above. On a yes, edit those fields and run `approve` again; with nobody to answer, write the line and stop. A changed question, reader or scope, or a chapter added or removed, is not a conclusion change: show the whole outline.

Changing an argument field later, or adding or removing a chapter, needs the gate again; `check` fails until it is re-approved. Heading wording and figures or clippings can change without it: note each change under "Changes after approval" in the outline and name it in the final report. Going from `figures: none` to having figures, or the other way, changes an argument field and needs the gate again.

### 3. Material

Gather per chapter claim, and look for evidence against each claim too. Keep material whose conditions (scale, industry, constraints, period) hold for the reader's conditions. Keep a paragraph only if deleting it would leave a hole in the reader's decision, understanding or verification (inform: understanding). When the request asks for a count ("at least 3 weaknesses"), do not drop it silently: meet it with material that applies, or say in the report why it was not met.

In `material.md`, per chapter, note the counter-evidence you discarded and why; it goes into the final report. Note there too what each fact about the reader's own organization rests on (Citations and quotes in `elements.md`).

Material that changes the conclusion is a normal outcome, not a failure; do not hold on to the first conclusion to avoid the gate. Write the change under "Conclusion changes" and take it to the gate as a diff, with the chapter claims that change along with it (step 2). A chapter's claim that changes while the conclusion stays is an ordinary outline edit: update it and run `approve` again after the user's yes.

When a skill that saves and numbers sources is installed, use it. Otherwise put the URL next to each claim and report "sources not archived or matched".

### 4. Figures

Read `references/elements.md` (Figures, Data charts, Screenshots and clippings, Figure and table numbers) and, in the project's guide and then the user's guide, the Notation and layout section and the lessons scoped to `elements`, first.

Draw figures with `diagram:typed-diagram` (notation: flow, sequence, comparison) or `diagram:one-page-diagram` (overview) when the `diagram` plugin is installed; otherwise tell the user it is available from this marketplace and draw them another way. Hand a chart of data to a chart or data-visualization skill when one is installed; when none is, make it from the data with a plotting library, or put the numbers in a table and say in the report that no chart was made. Never draw a chart by hand: its values must come from the data. Clippings come from the saved sources. Mark screenshots (numbers for the steps, a box on the control, before/after pairs) to `elements.md` Screenshots and clippings and, when the `diagram` plugin is installed, to its `one-page-diagram` reference `references/screenshots.md`; without the plugin, or when the installed one lacks that reference, mark them to the `elements.md` lines and say in the final report "screenshot marks: checked against elements.md only (diagram plugin not installed)" or "(diagram plugin has no screenshots reference; update it)", or "screenshots not marked" when they were left plain. A figure is no substitute for a clipping, or the other way round: each supports its chapter's claim in its own way.

### 5. Body

Read the Sentences section of `references/elements.md` (the voice by who acts, and plain, concrete words, for every type) and its sections for the elements the body uses (headings, tables, code, links, terms and so on) and, in the project's guide and then the user's guide, the Notation and layout section and the lessons scoped to `elements`, then write to the approved outline, chapters in order. As a rule each chapter opens with its claim and then its figure; a chapter that needs background first may start with it.

### 6. Structural check

```bash
CLAUDE_PLUGIN_DATA='${CLAUDE_PLUGIN_DATA}' python3 '${CLAUDE_PLUGIN_ROOT}/skills/doc-flow/scripts/doccheck.py' check <document.md> --outline <outline.md>
```

It reads the document as it renders: HTML comments outside code blocks are skipped, except an include line, a one-line `<!-- name: file -->` that the build replaces.

| Fail id | Means | Go back to |
|---|---|---|
| `approval` | no approval, an argument field changed after it, or a `trial:` line | 2 |
| `outline` | a field is missing or malformed | 1 |
| `figures-zero` | no figure or clipping, and no approved `figures: none (<reason>)` | 4 |
| `chapters` | the number of chapters differs from the outline, or they come in another order | 5, or 1 if the outline should change |

`report` lines are information, not targets: `chapter-wording` (a heading differs from the outline), `figure-list` (the document does not show a planned figure; its name in running text, in a link or in code does not count), `figure-file` (an image's relative path names no file next to the document: make the figure, or check that the build puts it there), `conclusion-chapter` and `conclusion-first-chapter` (where the conclusion anchor appears), `conclusion-strength` (the first prose paragraph with the anchor, in the first chapter where it appears, drops a hedge the outline's conclusion has or adds a word of certainty it lacks, or the anchor is only in a heading and nothing was compared; word lists only, so a hedge word anywhere in that paragraph counts even when it is about something else, and later paragraphs are not read; a prompt for step 7's comparison), `changes-after-approval`, and prose characters, tables, headings, figures, prose per figure. Three come from `elements.md`; fix what they find before sending, unless the finding does not hold (a reference to another document's figure): `heading-skip` (a heading level skipped), `open-items` (an open-item marker left in) and `xref-undefined` / `xref-duplicate` (a figure or table number referred to with no caption, or given by two captions). Length and the number of tables do not decide whether a reader accepts a document, and a minimum number of figures would be a quota. Name the reports that matter in the final report.

When the type's reference has a Check section (a blog article's preflight list, a proposal's prose count), go through it now.

### 7. Argument read

```bash
CLAUDE_PLUGIN_DATA='${CLAUDE_PLUGIN_DATA}' python3 '${CLAUDE_PLUGIN_ROOT}/skills/doc-flow/scripts/doccheck.py' skeleton <document.md> --outline <outline.md> --full <N> [--full <N>]
```

A `size: short` document may skip this step when its type's reference allows it; the report says it was skipped and why, and that the body was compared with the outline only through `conclusion-strength`; for `inform`, which gets no such line, that the body was not compared with the outline's argument. Where one read in step 9 covers the argument row instead (a blog article's does), the report says that, and what it was compared with.

The skeleton holds the title, the reader, the after-reading action, the whole opening, every heading with its first paragraph, the figures, and the full text of the chapters named with `--full` (one or two, the ones carrying the most weight). Add the reader's block from the guide. Give this to a new subagent (not a fork), on a Claude model other than the one writing when the Agent tool takes a model (for example `sonnet` when the writer is Opus). Give it nothing else: not the outline's conclusion, not the material. An outside model (Gemini, Codex) reads it only when the user agrees to send the text out.

Ask for this, in this form:

1. The conclusion as you read it, in one sentence (inform: what the reader now knows).
2. For each chapter: does it support that conclusion? yes / no / unclear, with one line why.
3. For each full chapter: does the body support the chapter's opening claim?
4. Paragraphs that do not matter to this reader.
5. The missing step in the argument, if any.
6. The conclusion's conditions (when, for whom, on what assumption it holds), how certain the body says it is (the words that say so), and what it asks the reader to do.

Save the answer as `argument-read.md`. Then compare items 1 and 6 with the outline's `conclusion`, `would change if` and `after reading`. A body that states the conclusion more strongly than the approved outline (fewer conditions, more certainty, a bigger request) is a finding: soften the body in step 5, or, when the material supports the stronger claim, take it to the gate as a conclusion change. A mismatch with the outline's conclusion, or a "no", is a diagnosis, not an automatic restart: decide whether the body's writing is at fault (fix it in step 5) or the outline's argument is (step 1, then the gate), and say which in the report. An "unclear" chapter is rewritten and the read runs once more; if it is still unclear, show the user. After any change to the body, run step 6 again, so the final report gives the results for the document as sent.

### 8. Look at it as the reader will

Open the deliverable the way the reader will receive it: the built HTML in a browser (doc-review's `scripts/render.sh` renders a page, or a part of it, to an image), the PDF, the CMS preview, the slide or the printout. Look at the composed page, not a figure on its own: a figure whose colors or spacing come from the page looks different alone. Check every figure, table and screenshot at full size against `elements.md`: nothing overlaps or is cut off, the smallest text can be read, every table has its columns in place, colors still read in black and white when it will be printed, and nothing in an image must not leave. When the reader may open it on a phone, look at a narrow width too.

Fix what you find in step 5, run step 6 again, then rebuild the deliverable and look at it once more, so the report describes the version that is sent. When the deliverable cannot be opened here (no browser, no build, no access to the CMS), report "not visually checked" and what was not looked at; never say it was looked at.

### 9. Check skills

Run the installed check skills in this order:

| Layer | Use | When none is installed |
|---|---|---|
| Above the sentence (reader, scope, structure, naming, figures) | `doc-review` from this plugin, told that doc-flow called it (it then leaves the sentence layer to the rows below) | always installed with this plugin |
| Argument, line by line on the full text | `critical-thinking` (`logic`) from the natural-japanese plugin | report "layer not checked" and give the install commands in the next row (the same plugin) |
| Sentence polishing, last | for Japanese, `natural-japanese` from the same plugin; for another language, a sentence skill that is installed; never on a contract (doc-review's `contract.md` says why) | report "layer not checked" and give the install commands: `/plugin marketplace add coji/natural-japanese`, then `/plugin install natural-japanese@natural-japanese` |

Run `doc-review` on every page this work changed that someone other than its writer reads to decide or to work from, inside the company or outside (the range in doc-review's Order), not only the one the outline is for: an installation guide updated along with the operating manual, a page that is already out and got three new lines. Those are the pages nobody rereads. A page changed along the way needs no outline of its own for this; the sentence row covers it too, since doc-review leaves that layer to doc-flow here.

Hand each review to a new subagent when the Agent tool is available: the one who wrote a passage sees why it is there, not whether the reader needs it. A review has run when its report exists, in doc-review's form; loading the skill or running its scan is not a review.

For a `size: short` document, the type's reference may have one read cover the first two rows (a blog article's does); the report then says so for the argument row.

Never imitate a missing check skill; a check that did not run is reported as not run.

Then report to the user: the check results and the reports that matter, whether the deliverable was looked at as rendered (or "not visually checked"), the argument read and what was done about it, the counter-evidence discarded and why, the changes after approval and the conclusion changes, the steps skipped for `size: short` and why, any requested count not met and why, and the layers not checked. When the type's reference has an After publishing section, name what it asks for once the document is out.

After the report, run `doccheck.py gaps` and offer what it lists as candidates (see "Promote"). This is the only place in the flow that offers a promotion; never at step 1, where it would interrupt the document being started.

### 10. Send-back

When the reader sends the document back (for an article: an editor, a reviewer, or the author after reading the draft), record the lessons before changing anything else. With no guide, offer again to create one; when that is declined or nobody can answer, put the lessons in the report to the user instead, in the same form. One line per lesson under Lessons in `writing-guide.md`, with its scope (a reader, a document type, or all), where the send-back is recorded, and the reader's own words kept apart from the lesson drawn from them. A standing assumption about the reader goes under their block in Readers. Then take stock of the lines with the same scope: merge duplicates, and rewrite or delete what the new line supersedes.

Also log each lesson whose scope is a document type, the elements, or all, whether or not there is a guide:

```bash
CLAUDE_PLUGIN_DATA='${CLAUDE_PLUGIN_DATA}' python3 '${CLAUDE_PLUGIN_ROOT}/skills/doc-flow/scripts/doccheck.py' gap add --kind lesson --scope <type, elements, or all> --text "<lesson>"
```

The scope is the outline's `type` (for `other (<name>)`, the name); `elements` for a lesson about the form of one element whatever the type (a table, a figure, a link); or `all`. A lesson about one reader is not logged. Write the general lesson only, in one sentence: no company, client or person names, no reader's words, nothing quoted from the document.

Go back by the reason: the argument → step 1; the material → step 3; the figures → step 4; the layout as rendered → step 5, then step 8; the sentences → step 9. Whichever step you go back to, first read the reference for the outline's `type` again, and record what it asks to compare after a rewrite (for a proposal, the prose lines and characters) before changing the document.

## Promote

The gap log counts; it does not decide. A `candidate` line from `doccheck.py gaps` means that a type or shape needed `other (<name>)` three times, or that the same lesson was logged three times. That is a reason to ask, not to promote: three repeats from one client may be that client's rule, and one serious case (a send-back that lost the decision, a figure that misled the reader) may deserve promotion on its own, with no candidate line. The script counts only identical lessons: read the open lessons yourself, and treat three that say the same thing in other words as a candidate too.

Offer promotion at the end of the work, after step 9's report, or when the user asks to review what the log has collected (then start with `doccheck.py gaps`). Never at step 1. Promote only on the user's own yes, asked with a question they answer (AskUserQuestion where available); a message relayed by another session, or silence, is not a yes. When nobody can answer, list the candidates in the report and promote nothing.

For each candidate, show what was logged (the question lines `gaps` prints for a type or shape, or the lesson), say whether it looks general or tied to one client or reader, and ask which scope it goes to, or none:

| Scope | Where it goes |
|---|---|
| This project | the project's `writing-guide.md`. A lesson: its line under Lessons (step 10 has usually written it already: check that it is there and merge duplicates). A type or shape: a `### other (<name>)` block under Types and shapes, saying what this kind of document needs (its chapters and their roles, what sends it back) |
| All of the user's projects | the user's guide, `~/.claude/writing/writing-guide.md`, created from `templates/writing-guide.md` when it does not exist yet. The same sections as a project guide except Readers, which belong to a project |
| Every user | this plugin's references, through a PR (below) |

A `promoted before: <date> to <scope>` line under a candidate means it was put into a guide before and kept coming back. The log is shared by all of the user's projects and does not say which project's guide got it, so look: when it is in the guide of that scope that applies here (this project's guide for `project`, the user's guide for `user`), offer only a wider scope, or none; when this project's guide does not have it, this project is still an option.

Then mark the entries with the scope the user picked, so they stop counting: `doccheck.py gap done --to <project|user|public> <type|shape> <name>`, or `doccheck.py gap done --to <scope> --id <N> [--id <N> ...]` for lessons. A type or shape kept in a guide is still written `other (<name>)` in outlines, because the script knows a type or shape only from the plugin's references; it is logged again and comes back as a candidate with its `promoted before` line.

### Every user: a PR to this plugin

1. Draft the change in a clone of the plugin's repository, https://github.com/shibamasa-dev/claude-code-plugins (a fork when you cannot push there), under `plugins/writing/skills/doc-flow/references/`:
   - a type: a new `references/<name>.md` laid out like `proposal.md` (what sends it back, outline, material, body). `doccheck.py` knows a type by its reference file, so the new file is all it needs.
   - a shape: a new `## <name>: <what it does>` section in `argument-shapes.md` with its chapter order and roles, and a short pair in `examples.md`. `doccheck.py` knows a shape by that heading.
   - a lesson: a row or a line in the reference of its scope (`elements`: `elements.md`, under the element it is about; `all`: `argument-shapes.md`).
   Build it from what the logged cases share (`gaps` prints each one's question line) and from the user's description of them, not from any one document.
2. Remove every company, client, product and person name and anything that would identify a reader. Then read the diff itself, line by line, for anything else that identifies the user or a client: a quoted phrase, a detail of the case, a date or a number from one document. The repository is public.
3. Follow that repository's contribution rules (its CLAUDE.md and CONTRIBUTING.md: version bump, CHANGELOG, tests) and open a PR. Do not merge it.
4. Mark the entries with `--to public`.

Until the PR is merged and the plugin updated, documents of that type or shape still use `other (<name>)` and are logged again; read the drafted reference from the PR for them, and do not offer the same promotion while that PR is open.
