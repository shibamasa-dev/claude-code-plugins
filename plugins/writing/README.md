# writing

English | [日本語](README.ja.md)

Skills for writing documents for outside readers.

## Install

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install writing@shibamasa-plugins
```

## Skills

| Skill | Use it for |
|---|---|
| `doc-flow` | Writing a document someone outside the team will read: a research report or a proposal for a client, or a long-form public article (a tech blog post, an essay, a how-to; not social posts). It owns the order of the work and the gates, and leaves sentence and layout checks to the check skills you have installed |

`doc-flow` runs nine steps:

1. **Outline** from the document type's reference, the shapes (`consult`, `compare`, `problem-target`, `argue`, `inform`; one primary shape) and the lines of the project's `writing-guide.md` that apply: the question, the reader, what they do after reading, the scope, a provisional conclusion and what would change it, a role and claim per chapter, the figures and source clippings with the chapter each supports
2. **Gate**: you approve the outline. It stops only when nobody can answer, and then reports the outline's path
3. **Material** per chapter claim. Material is kept when its conditions hold for the reader's; discarded counter-evidence is noted and reported. Material that changes the conclusion or a claim sends the outline back to the gate
4. **Figures and clippings** from the planned lists (figures drawn with the `diagram` plugin when installed)
5. **Body** to the approved outline
6. **Structural check** with `doccheck.py`
7. **Argument read**: a fresh subagent on another model gets the skeleton, one or two chapters in full and the reader's assumptions, but not the conclusion. A mismatch is diagnosed as the body's writing or the outline's argument
8. **Check skills**: above the sentence, then the argument line by line, then sentence polishing
9. **Send-back**: each lesson becomes a guide line with its scope, the reader's words kept apart; then back to the step the reason points to

### Cases the references do not cover yet

When no reference fits the document, the outline says `type: other (<name>)` or `shape: other (<name>)` instead of forcing it into a listed one (`<name>` is a short English name in lowercase, words joined by `-`, as a reference file would be named); such an outline is approved and checked like the others. Approving it adds a line to a gap log, and so does each general lesson from a send-back (scoped to a document type or to all documents, never to one reader). At the start of the next run, `doc-flow` reads the log with `doccheck.py gaps`; once a type, a shape or the same lesson has come up three times, it offers to promote it into the plugin's references through a PR to this repository, with every name removed, and only on your yes. Promoted entries stop counting.

### What the structural check fails on

| Fail | When |
|---|---|
| `approval` | the outline has no approval, or its argument changed after it (shape, question, reader, after reading, scope, conclusion, what would change it, `figures: none`, a chapter's role or claim, the number of chapters) |
| `outline` | the outline misses a field or has a malformed one |
| `figures-zero` | the document has no figure or source clipping, and the approved outline does not say `figures: none (<reason>)` |
| `chapters` | the document has another number of H2 chapters than the outline, or has them in another order |

Everything else is reported, not judged: a heading worded differently from the outline, a planned figure not found, where the conclusion phrase first appears, the changes noted after approval, prose length, tables, headings and figures. Heading wording and figures can change without a new approval; they are noted in the outline and named in the final report. Adding or dropping `figures: none` does need a new approval. A figure is found by the string the outline gives for it (an image path, the file name in an include line, a caption), or as a Markdown image, `<img>`, `<svg>`, `<figure>` or a `mermaid` block.

### Check skills it calls

| Layer | Skill, when installed |
|---|---|
| Above the sentence, sources | any document-review or source-collection skill you have |
| Argument, line by line | `critical-thinking` from [coji/natural-japanese](https://github.com/coji/natural-japanese) |
| Sentence level (Japanese) | `natural-japanese` from the same plugin |
| Figures | `diagram:typed-diagram`, `diagram:one-page-diagram` from this marketplace |

A layer with no skill installed is reported as not checked.

The article kinds, the per-section plan and the page rules in `references/blog-article.md` are adapted from [minorun365/minorun-blog-skill](https://github.com/minorun365/minorun-blog-skill) (Apache-2.0). Its NOTICE and the license text are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Configuration

No settings and no hooks.

### Where files go

| What | Where |
|---|---|
| The document | where you keep it |
| `writing-guide.md` (scoped lessons, reader assumptions, an article's voice, real before/after pairs) | the folder that holds your documents; the nearest one up to the repo root is used. Commit it with the documents |
| `outline.md`, `material.md`, `argument-read.md` | `.context/writing/<document name>/` in the document's repo (`.context/` is added to `.git/info/exclude`). Outside a git repo, next to the document as `<document name>.outline.md` and so on |
| The gap log, `gaps.jsonl` (dates, type and shape names, each outline's question line, general lessons with their scope) | `doc-flow/` in the plugin's data directory (`~/.claude/plugins/data/<id>/`), or `~/.claude/state/writing/doc-flow/` when a command runs without that directory. Uninstalling the plugin from the last place it is installed deletes the data directory and the log with it, unless you pass `--keep-data`; a log under `~/.claude/state/` is not touched |

## Limitations

- Document types: research reports (`references/research-report.md`), proposals (`references/proposal.md`) and blog articles (`references/blog-article.md`), picked by the outline's `type`. Social posts (X, short announcements) are not covered. Any other type or shape is written as `other (<name>)` and gets no type- or shape-specific guidance until it is promoted
- The gap log counts only identical lessons (after normalizing width, case and spacing and dropping a closing period; other symbols count); lessons worded differently are compared by Claude when it reads the log. A document is recognized by its question line only, so one whose question changes before it is approved again is counted twice
- `doccheck.py` reads Markdown. A document built into HTML is checked from its Markdown source
- HTML comments outside code blocks are skipped, so headings and images inside them do not count, and nor do images or `mermaid` blocks shown inside a code block. The one exception is an include line, a one-line `<!-- name: file -->`
- Whether material holds for the reader, whether a paragraph leaves a hole when deleted, and whether a chapter builds toward the conclusion are judgment; the script does not check them

## Requirements

- Python 3.9 or later (standard library only)

## Tests

```bash
bash plugins/writing/tests/run-all.sh
```
