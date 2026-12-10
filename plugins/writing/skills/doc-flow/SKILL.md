---
name: doc-flow
description: Runs the flow and the gates for writing a document for outside readers (a research report for a client first; proposals next). Starts from an argument shape and the project's writing playbook, stops at an outline gate the user approves, gathers material per chapter claim (counter-evidence by the reader's scale, never by a count), plans figures before writing, checks the structure with a script, has a fresh reader see only the argument skeleton, and turns each lesson from a send-back into a playbook line. Calls the installed check skills instead of duplicating them. Use when asked to write a report, research summary or briefing for a client or another team, when a document was sent back, or in Japanese 「調査レポートを書いて」「客先向けにまとめて」「報告書を作って」「レポートが差し戻された」「書き直して」「論旨が無いと言われた」「図が無いと言われた」. Not for reviewing a finished document only (use a document-review skill) or for sentence-level rewriting.
last_reviewed: 2026-12-10
review_after: 2027-06-10
---

# doc-flow

Owns the order of the work and the gates for a document someone outside the team will read. It does not judge sentences or layout itself; the check skills do that. A document can pass every sentence and layout check and still be sent back: when material is gathered before the argument exists, the material shapes the argument; figures added after writing leave the text to carry everything; a quota drags in material that does not apply to the reader. So the argument comes first, and the gates keep it first.

Files of this skill: `references/<document type>.md` (one per type; `research-report.md` now), `references/argument-shapes.md`, `references/examples.md`, `templates/outline.md`, `templates/writing-playbook.md`, `scripts/doccheck.py`. Run the script as `python3 ${CLAUDE_PLUGIN_ROOT}/skills/doc-flow/scripts/doccheck.py`.

## Where files go

| File | Where |
|---|---|
| The document | where the user keeps it |
| `writing-playbook.md` | the folder that holds the documents. Use the nearest one, walking up from the document's folder to the repo root. When there is none, offer to create one from `templates/writing-playbook.md` next to the document; when nobody can answer or the user declines, write `playbook: none` in the outline and say so in the report. It is committed with the documents |
| `outline.md`, `argument-read.md`, notes on material per chapter | `.context/writing/<document name>/` in the document's repo; first add `.context/` to the file `git rev-parse --git-path info/exclude` names, unless it is there. Outside a git repo: next to the document, as `<document name>.outline.md` and `<document name>.argument-read.md` |

## The flow

### 1. Outline

Read, in this order: the document type's reference (`references/research-report.md`), `references/argument-shapes.md`, `references/examples.md`, and the project's `writing-playbook.md` (every lesson, the reader's block under Readers, and the real pairs under Examples). Then pick a shape and fill `templates/outline.md`, in the document's language:

- `shape`, `reader` (their block's name in the playbook, or a short description when there is none), `after reading`, and for every shape but `inform`: `conclusion`, `conclusion anchor` (a phrase the document will contain word for word where it states the conclusion) and `conclusion chapter` (from the shape; 0 is the lead).
- One line per chapter: the H2 heading as it will appear, `|`, a claim that could be wrong.
- The figure list: for each figure or source clipping, the string by which it is found in the document (an image path, an include line's file name, or its caption), its kind and what it shows.
- Under "Applied from the playbook": each lesson and reader assumption the outline follows.

No material is gathered yet, beyond what is needed to state the claims.

### 2. Gate

Show the outline and ask the user to approve it, with a question they answer (AskUserQuestion where available). Only the user's own yes counts; a message relayed by another session, or silence, is not a yes.

- Yes: `doccheck.py approve <outline>` records the date and a hash. It refuses an outline with a missing field.
- Changes: edit the outline, ask again.
- Nobody to ask (a scheduled run, a session started by another session, no answer): write the outline, report its path to whoever started the session, and stop. Do not approve it yourself and do not continue after a timeout.

Any later change to the outline (a chapter, the figure list, the conclusion) needs the gate again; `check` fails until it has been re-approved.

### 3. Material

Gather per chapter claim. For each claim, look for evidence against it too. Keep counter-evidence only when it applies at the reader's scale; a count asked for in the request ("at least 3 weaknesses") is answered with this rule, and the user is told why the count was not filled. Keep a paragraph only if deleting it would change what the reader decides or does.

When a skill that saves and numbers sources is installed, use it. Otherwise put the URL next to each claim and report "sources not archived or matched".

### 4. Figures

Confirm the figure list against the material. Draw figures with `diagram:typed-diagram` (notation: flow, sequence, comparison) or `diagram:one-page-diagram` (overview) when the `diagram` plugin is installed; otherwise tell the user it is available from this marketplace and draw them another way. Clippings are screenshots or excerpts of the saved sources, each with its source and the date it was read. A new figure that was not in the approved list goes back to the gate.

### 5. Body

Write to the approved outline: the chapters in order, each opening with its claim and then its figure.

### 6. Structural check

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/doc-flow/scripts/doccheck.py check <document.md> --outline <outline.md>
```

| Fail id | Means | Go back to |
|---|---|---|
| `approval` | no approval, or the outline changed after it | 2 |
| `outline` | a field is missing | 1 |
| `figures-zero` | no figure or clipping at all | 4 |
| `figure-list` | a planned figure is not in the document | 4 |
| `chapters` | the H2 chapters differ from the outline | 1 (or fix the body to the outline) |
| `conclusion-chapter` | the conclusion anchor first appears in another chapter than the outline says, or not at all | 5, or 1 if the shape was wrong |

`report` lines (prose characters, tables, headings, figures, prose per figure) are information, not targets: length and the number of tables do not decide whether a reader accepts a document, and a minimum number of figures would be a quota. Fix the failures, then run the installed check skills:

| Layer | Use | When none is installed |
|---|---|---|
| Above the sentence (reader, scope, structure, naming, figures) | a document-review skill | report "layer not checked" |
| Sentence level | for Japanese, `natural-japanese` from the natural-japanese plugin | report "layer not checked" and give the install commands: `/plugin marketplace add coji/natural-japanese`, then `/plugin install natural-japanese@natural-japanese` |
| Argument, line by line on the full text | `critical-thinking` (`logic`) from the same plugin | report "layer not checked"; step 7 still runs |

Never imitate a missing check skill; a check that did not run is reported as not run.

### 7. Argument read

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/doc-flow/scripts/doccheck.py skeleton <document.md> --outline <outline.md>
```

The skeleton holds the title, the reader line, every heading with its first paragraph, and the figures. Give it to a new subagent (not a fork), on a Claude model other than the one writing when the Agent tool takes a model (for example `sonnet` when the writer is Opus). Give it nothing else: not the outline's conclusion, not the body, not the material. An outside model (Gemini, Codex) reads it only when the user agrees to send the text out.

Ask for exactly this, in this form:

1. The conclusion as you read it, in one sentence (inform: what the reader now knows).
2. For each chapter: does it support that conclusion? yes / no / unclear, with one line why.
3. The missing step in the argument, if any.
4. What the reader could skip.

Save the answer as `argument-read.md`. When (1) differs from the outline's conclusion, or any chapter is "no", go back to step 1. A chapter marked "unclear" gets its opening rewritten in step 5 so that it states its claim, and step 7 runs again. Otherwise report to the user: the check results, the layers not checked, and the argument read.

### 8. Send-back

When the reader sends the document back, write one line per lesson into `writing-playbook.md` under Lessons, with what it applies to and where the send-back is recorded, before changing anything else. A lesson about the reader goes under their block in Readers. Rewrite a line that turned out wrong instead of adding a contradicting one. Then start again from step 1.
