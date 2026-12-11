# Changelog

Changes to the writing plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are the `version` in plugin.json.

## [0.2.0] - 2026-12-11

### Changed
- **Breaking:** the per-project file that `doc-flow` reads and offers to create is now `writing-guide.md` (was `writing-playbook.md`), from `templates/writing-guide.md`. The old name is not read and there is no fallback: rename the file in your project. The outline field `playbook:` is now `guide:`, so `doccheck.py` fails an outline that still has `playbook:`. Sections Lessons, Readers and Examples are unchanged

## [0.1.0] - 2026-12-10

### Added
- `doc-flow` skill: the flow and the gates for writing a document for outside readers, starting with research reports. Nine steps: an outline from the question, the reader, the scope and a provisional conclusion with what would change it, built on a primary argument shape and the playbook lines that apply; a gate the user approves, which stops only when nobody can answer; material per chapter claim, kept when its conditions hold for the reader's, with discarded counter-evidence reported and a path back to the gate when the material changes the argument; figures and source clippings planned per chapter claim; the body; a structural check; an argument read by a fresh subagent on another model, given the skeleton, one or two full chapters and the reader's assumptions; the installed check skills (above the sentence, argument, sentence polishing); and each lesson from a send-back recorded as a scoped playbook line, then a return to the step its reason points to. A layer with no check skill installed is reported as not checked
- `scripts/doccheck.py`: `approve` records the approval with a hash of the argument fields only; `check` fails on a missing or stale approval, a missing or malformed outline field, zero figures and clippings (unless the approved outline says `figures: none (<reason>)`), and chapters that differ in number or order, and reports heading wording, planned figures not found, where the conclusion phrase appears, changes after approval, prose length, tables, headings and figures; `skeleton` prints the argument skeleton for the fresh reader, with `--full N` for whole chapters. Both read the document as it renders: HTML comments outside code blocks are skipped, except a one-line include line `<!-- name: file -->`, and images and `mermaid` blocks inside code blocks are not counted as figures
- References: `research-report.md`, `argument-shapes.md` (consult, compare, problem-target, inform, and chapter roles) and `examples.md`; templates for the outline and the playbook
