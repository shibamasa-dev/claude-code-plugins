# Changelog

Changes to the writing plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are the `version` in plugin.json.

## [0.1.0] - 2026-12-10

### Added
- `doc-flow` skill: the flow and the gates for writing a document for outside readers, starting with research reports. Eight steps: outline from an argument shape and the project's `writing-playbook.md`, an outline gate the user approves, material per chapter claim (counter-evidence by the reader's scale, never by a count), figures planned before writing, the body, a structural check, an argument read by a fresh subagent that sees only the skeleton, and each lesson from a send-back written as one playbook line. Hands the sentence, above-sentence, source and line-by-line argument checks to the installed skills and reports a layer as not checked when none is installed
- `scripts/doccheck.py`: `approve` records the outline approval with a hash; `check` fails on a missing or stale approval, an incomplete outline, zero figures and clippings, a planned figure missing from the document, chapters that differ from the outline, and a conclusion outside the chapter the shape puts it in, and reports prose length, tables, headings and figures as information; `skeleton` prints the argument skeleton for the fresh reader
- References: `research-report.md`, `argument-shapes.md` (consult, compare, problem-target, inform) and `examples.md`; templates for the outline and the playbook
