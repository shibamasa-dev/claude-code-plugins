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
| `doc-flow` | Writing a document someone outside the team will read, starting with research reports for a client. It owns the order of the work and the gates, and leaves sentence and layout checks to the check skills you have installed |

`doc-flow` runs eight steps:

1. **Outline** from an argument shape (`consult`, `compare`, `problem-target`, `inform`), the document type's reference and the project's `writing-playbook.md`: the reader, what they do after reading, the conclusion and the chapter that states it, a claim per chapter, the figure list
2. **Gate**: you approve the outline. Nothing is gathered or written before that; with nobody to ask, it stops and reports the outline's path
3. **Material** per chapter claim. Counter-evidence is kept when it applies at the reader's scale, never by a count
4. **Figures** from the planned list (drawn with the `diagram` plugin when installed)
5. **Body** to the approved outline
6. **Structural check** with `doccheck.py`, then the installed check skills
7. **Argument read**: a fresh subagent sees only the headings, first paragraphs and figures, and says what conclusion it reads
8. **Send-back**: each lesson becomes one line in `writing-playbook.md` before the next outline

### What the structural check fails on

| Fail | When |
|---|---|
| `approval` | the outline has no approval, or changed after it |
| `outline` | the outline misses a field |
| `figures-zero` | the document has no figure or source clipping |
| `figure-list` | a figure from the outline's list is not in the document |
| `chapters` | the document's H2 chapters differ from the outline |
| `conclusion-chapter` | the conclusion first appears in another chapter than the outline names |

Prose length, tables and heading counts are reported, not judged: in the reports the checks were built from they did not separate the sent-back versions from the accepted ones. A figure is found by the string the outline's figure list gives for it (an image path, the file name in an include line, a caption), or as a Markdown image, `<img>`, `<svg>`, `<figure>` or a `mermaid` block.

### Check skills it calls

| Layer | Skill, when installed |
|---|---|
| Sentence level (Japanese) | `natural-japanese` from [coji/natural-japanese](https://github.com/coji/natural-japanese) |
| Argument, line by line | `critical-thinking` from the same plugin |
| Figures | `diagram:typed-diagram`, `diagram:one-page-diagram` from this marketplace |
| Above the sentence, sources | any document-review or source-collection skill you have |

A layer with no skill installed is reported as not checked.

## Configuration

No settings and no hooks. Nothing goes into the plugin's data directory.

### Where files go

| What | Where |
|---|---|
| The document | where you keep it |
| `writing-playbook.md` (lessons, reader assumptions, real before/after pairs) | the folder that holds your documents; the nearest one up to the repo root is used. Commit it with the documents |
| `outline.md`, `argument-read.md` | `.context/writing/<document name>/` in the document's repo (`.context/` is added to `.git/info/exclude`). Outside a git repo, next to the document as `<document name>.outline.md` and `<document name>.argument-read.md` |

## Limitations

- Document types: research reports only. Proposals and weekly reports get their own reference files later
- `doccheck.py` reads Markdown. A document built into HTML is checked from its Markdown source
- Whether counter-evidence applies at the reader's scale, and whether a chapter builds toward the conclusion, are judgment; the script does not check them

## Requirements

- Python 3.9 or later (standard library only)

## Tests

```bash
bash plugins/writing/tests/run-all.sh
```
