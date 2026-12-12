---
name: doc-flow
description: Runs the flow and the gates for writing a document for outside readers (a research report or a proposal for a client). Starts from the question, the reader and a provisional conclusion that the user approves at a gate, lets the material change that conclusion (back through the gate), keeps material whose conditions hold for the reader's, plans figures and source clippings per chapter claim, checks the structure with a script, has a fresh reader on another model read the argument before the sentence checks, and records each lesson from a send-back as a scoped guide line. Calls the installed check skills instead of duplicating them. Use when asked to write a report, research summary, briefing or proposal for a client or another team, when a document was sent back, or in Japanese 「調査レポートを書いて」「客先向けにまとめて」「報告書を作って」「提案書を書いて」「提案資料を作って」「提案書が差し戻された」「レポートが差し戻された」「書き直して」「論旨が無いと言われた」「図が無いと言われた」. Not for reviewing a finished document only (use a document-review skill) or for sentence-level rewriting.
last_reviewed: 2026-12-12
review_after: 2027-06-12
---

# doc-flow

Owns the order of the work and the gates for a document someone outside the team will read. It does not judge sentences or layout itself; the check skills do that. A document can pass every sentence and layout check and still be sent back: when material is gathered before the question is clear, the material shapes the argument; figures added after writing leave the text to carry everything; a quota drags in material that does not apply to the reader. So the question and a provisional answer come first, the material is allowed to change the answer, and the gates sit only where a wrong turn is expensive.

Files of this skill: `references/<document type>.md` (one per type: `research-report.md`, `proposal.md`), `references/argument-shapes.md`, `references/examples.md`, `templates/outline.md`, `templates/writing-guide.md`, `scripts/doccheck.py`. Run the script as `python3 ${CLAUDE_PLUGIN_ROOT}/skills/doc-flow/scripts/doccheck.py`.

## Where files go

| File | Where |
|---|---|
| The document | where the user keeps it |
| `writing-guide.md` | the folder that holds the documents. Use the nearest one, walking up from the document's folder to the repo root. When there is none, offer to create one from `templates/writing-guide.md` next to the document; when nobody can answer or the user declines, write `guide: none` in the outline and say so in the report. It is committed with the documents |
| `outline.md`, `material.md` (notes per chapter), `argument-read.md` | `.context/writing/<document name>/` in the document's repo; first add `.context/` to the file `git rev-parse --git-path info/exclude` names, unless it is there. Outside a git repo: next to the document, as `<document name>.outline.md` and so on |

## The flow

A request to check a finished document starts at step 6, against its approved outline (with no outline, write one from the document and take it through the gate first).

### 1. Outline

Decide the document type first (a research report, or a proposal that asks the reader to decide) and write it as the outline's `type`. Then read, in this order: that type's reference (`references/research-report.md` or `references/proposal.md`), `references/argument-shapes.md`, `references/examples.md`, and the project's `writing-guide.md` (the lessons whose scope matches this reader or document type, the reader's block under Readers, and the real pairs under Examples). Then fill `templates/outline.md`, in the document's language:

- `question`, `reader` (their block's name in the guide, or a short description when there is none), `after reading`, `scope`.
- `shape`: one primary shape; chapters of another shape may sit inside it.
- For every shape but `inform`: a provisional `conclusion` and `would change if`, one line on the finding that would change it.
- One line per chapter: the H2 heading as it will appear, its role (`context`, `analysis`, `judgment`, `information`, `appendix`), and its claim. Analysis and judgment chapters need a claim that could turn out wrong.
- Figures (structure) and clippings (evidence from the sources), each with the string by which it will be found in the document (a planned image path, include file name or caption; use that string when you embed it), the chapter whose claim it supports, and what it shows. When the document really needs none, write `figures: none (<reason>)` instead.
- Under "Applied from the guide": each lesson and reader assumption the outline follows.

When the material is already in hand (a proposal, a rewrite), the outline can be final now. Otherwise gather only what is needed to state the question and a provisional answer.

### 2. Gate

Show the outline and ask the user to approve it, with a question they answer (AskUserQuestion where available). Only the user's own yes counts; a message relayed by another session, or silence, is not a yes. A session started by another session still asks when the user can answer there.

- Yes: `doccheck.py approve <outline>` records the date and a hash of the argument fields (shape, question, reader, after reading, scope, conclusion, what would change it, `figures: none`, and each chapter's role and claim). It refuses an outline with a missing or malformed field.
- Changes: edit the outline, ask again.
- Nobody can answer (a scheduled run, no user reachable): write the outline, report its path to whoever started the session, and stop. Do not approve it yourself and do not continue after a timeout.

Changing an argument field later, or adding or removing a chapter, needs the gate again; `check` fails until it is re-approved. Heading wording and figures or clippings can change without it: note each change under "Changes after approval" in the outline and name it in the final report. Going from `figures: none` to having figures, or the other way, changes an argument field and needs the gate again.

### 3. Material

Gather per chapter claim, and look for evidence against each claim too. Keep material whose conditions (scale, industry, constraints, period) hold for the reader's conditions. Keep a paragraph only if deleting it would leave a hole in the reader's decision, understanding or verification (inform: understanding). When the request asks for a count ("at least 3 weaknesses"), do not drop it silently: meet it with material that applies, or say in the report why it was not met.

In `material.md`, per chapter, note the counter-evidence you discarded and why; it goes into the final report.

Material that changes the conclusion or a chapter's claim is a normal outcome, not a failure: update the outline and go back to step 2.

When a skill that saves and numbers sources is installed, use it. Otherwise put the URL next to each claim and report "sources not archived or matched".

### 4. Figures

Draw figures with `diagram:typed-diagram` (notation: flow, sequence, comparison) or `diagram:one-page-diagram` (overview) when the `diagram` plugin is installed; otherwise tell the user it is available from this marketplace and draw them another way. Clippings are screenshots or excerpts of the saved sources, each with its source and the date it was read. A figure is no substitute for a clipping, or the other way round: each supports its chapter's claim in its own way.

### 5. Body

Write to the approved outline, chapters in order. As a rule each chapter opens with its claim and then its figure; a chapter that needs background first may start with it.

### 6. Structural check

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/doc-flow/scripts/doccheck.py check <document.md> --outline <outline.md>
```

It reads the document as it renders: HTML comments outside code blocks are skipped, except an include line, a one-line `<!-- name: file -->` that the build replaces.

| Fail id | Means | Go back to |
|---|---|---|
| `approval` | no approval, or an argument field changed after it | 2 |
| `outline` | a field is missing or malformed | 1 |
| `figures-zero` | no figure or clipping, and no approved `figures: none (<reason>)` | 4 |
| `chapters` | the number of chapters differs from the outline, or they come in another order | 5, or 1 if the outline should change |

`report` lines are information, not targets: `chapter-wording` (a heading differs from the outline), `figure-list` (a planned figure is not found), `conclusion-chapter` and `conclusion-first-chapter` (where the conclusion anchor appears), `changes-after-approval`, and prose characters, tables, headings, figures, prose per figure. Length and the number of tables do not decide whether a reader accepts a document, and a minimum number of figures would be a quota. Name the reports that matter in the final report.

### 7. Argument read

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/doc-flow/scripts/doccheck.py skeleton <document.md> --outline <outline.md> --full <N> [--full <N>]
```

The skeleton holds the title, the reader, the after-reading action, every heading with its first paragraph, the figures, and the full text of the chapters named with `--full` (one or two, the ones carrying the most weight). Add the reader's block from the guide. Give this to a new subagent (not a fork), on a Claude model other than the one writing when the Agent tool takes a model (for example `sonnet` when the writer is Opus). Give it nothing else: not the outline's conclusion, not the material. An outside model (Gemini, Codex) reads it only when the user agrees to send the text out.

Ask for this, in this form:

1. The conclusion as you read it, in one sentence (inform: what the reader now knows).
2. For each chapter: does it support that conclusion? yes / no / unclear, with one line why.
3. For each full chapter: does the body support the chapter's opening claim?
4. Paragraphs that do not matter to this reader.
5. The missing step in the argument, if any.

Save the answer as `argument-read.md`. A mismatch with the outline's conclusion, or a "no", is a diagnosis, not an automatic restart: decide whether the body's writing is at fault (fix it in step 5) or the outline's argument is (step 1, then the gate), and say which in the report. An "unclear" chapter is rewritten and the read runs once more; if it is still unclear, show the user. After any change to the body, run step 6 again, so the final report gives the results for the document as sent.

### 8. Check skills

Run the installed check skills in this order:

| Layer | Use | When none is installed |
|---|---|---|
| Above the sentence (reader, scope, structure, naming, figures) | a document-review skill | report "layer not checked" |
| Argument, line by line on the full text | `critical-thinking` (`logic`) from the natural-japanese plugin | report "layer not checked" |
| Sentence polishing, last | for Japanese, `natural-japanese` from the same plugin | report "layer not checked" and give the install commands: `/plugin marketplace add coji/natural-japanese`, then `/plugin install natural-japanese@natural-japanese` |

Never imitate a missing check skill; a check that did not run is reported as not run.

Then report to the user: the check results and the reports that matter, the argument read and what was done about it, the counter-evidence discarded and why, the changes after approval, any requested count not met and why, and the layers not checked.

### 9. Send-back

When the reader sends the document back, record the lessons before changing anything else. With no guide, offer again to create one; when that is declined or nobody can answer, put the lessons in the report to the user instead, in the same form. One line per lesson under Lessons in `writing-guide.md`, with its scope (a reader, a document type, or all), where the send-back is recorded, and the reader's own words kept apart from the lesson drawn from them. A standing assumption about the reader goes under their block in Readers. Then take stock of the lines with the same scope: merge duplicates, and rewrite or delete what the new line supersedes.

Go back by the reason: the argument → step 1; the material → step 3; the figures → step 4; the sentences → step 8. Whichever step you go back to, first read the reference for the outline's `type` again, and record what it asks to compare after a rewrite (for a proposal, the prose lines and characters) before changing the document.
