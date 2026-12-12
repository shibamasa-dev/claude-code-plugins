# Changelog

Changes to the writing plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are the `version` in plugin.json.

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
