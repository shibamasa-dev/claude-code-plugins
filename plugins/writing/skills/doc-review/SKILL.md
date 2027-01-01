---
name: doc-review
description: Run it, even unasked, before a document goes to anyone else who will decide or work from it, inside the company or outside, and on each page changed when one already out is edited - a report, proposal, explainer, manual, installation guide, contract, article, slide deck. Only when asked - a README, spec, issue, PR, agent instructions (CLAUDE.md, a skill), notes to self. Reviews the document and its figures above the sentence (reader and purpose, what is in it, facts and sources, structure, names, figures, layout, agreement with the last version, stance) against the references doc-flow writes with. Start it before reading the file when asked to review a document, or when one was sent back as hard to read. Passing sentence checks is not passing. Hands the sentence layer to natural-japanese. Use for "review this document", or in Japanese 「レビューして」「出す前に見て」「客先に出して大丈夫か」「読みにくい」「頭に入ってこない」「図が分かりにくい」「何を決めればいいか分からない」. Not for code review, Markdown formatting of a README or spec only, or the visual design of slides.
last_reviewed: 2026-12-14
review_after: 2027-06-14
---

# doc-review

When a document is called hard to read, the cause usually sits above the sentences: what the reader is to decide is not at the top, one axis of decision is spread over every chapter, one thing has two names, two similar figures do not show how they differ. No sentence check finds these. This skill reads those layers from the top and leaves the sentences to a sentence skill, except three word-level checks no sentence skill covers (step 5).

It keeps no rules of its own about how a document is written. The rules are doc-flow's references, the same ones the writer used: the type references (`research-report.md`, `proposal.md`, `blog-article.md`, `slides.md`), `elements.md` and `argument-shapes.md`, in `${CLAUDE_PLUGIN_ROOT}/skills/doc-flow/references/`. This skill adds the order of the review, the questions per layer (`references/layers.md`), the report, and the one type doc-flow does not write (`references/contract.md`). A finding names the rule it rests on.

Run the scripts as

```bash
python3 '${CLAUDE_PLUGIN_ROOT}/skills/doc-review/scripts/scan.py' <document.md>
bash '${CLAUDE_PLUGIN_ROOT}/skills/doc-review/scripts/render.sh' <page.html> <out.png> [width] [height] [top] [whole height]
```

## Order

Unasked, this skill is for documents that someone other than the writer reads to decide something or to do their work, inside the company or outside. A README, a spec, an issue, a PR, instructions for agents and notes to self are reviewed when someone asks. For a kind not named here, judge by what its reader does with it.

When the work changed more than one such page, review each of them, one report per page.

Fix the upper layers first. A new structure rewrites the paragraphs, and new paragraphs rewrite the sentences; polishing from the bottom throws the polish away.

1. **Decide the type.** Say in one sentence who reads the document and what they do after reading; when you cannot, ask the writer, and when nobody can answer, infer it from the document and say in the report that it is inferred. When doc-flow wrote it, its outline (`.context/writing/<document name>/outline.md`, or `<document name>.outline.md` next to it) gives the type, the reader and what they do after reading; use them. The material notes beside it (`material.md`, or `<document name>.material.md`) hold what the claims rest on (layer 3). Decide the shape too (`argument-shapes.md`), from the outline or the kind of request, not from the layout the document has: a reply to a consultation is `consult` even when it is laid out as a comparison of options the writer brought in; only options the reader named make it `compare`. When neither the outline nor the request is at hand, ask the writer what was asked; when nobody can answer, say in the report that the shape is inferred, and put findings that depend on it (where the recommendation sits) under questions for the writer. Then read:
   - a research report, a progress report or a client report: doc-flow's `research-report.md`
   - a proposal, a cost or architecture explainer: `proposal.md`
   - a blog article: `blog-article.md`
   - a slide deck: `slides.md`, and for a client proposal deck `proposal.md` too
   - a contract, terms or a policy: `references/contract.md`, first, because some usual rules turn into errors there
   - anything else, an installation guide or operating manual included (doc-flow's `user-guide.md` is for writing one): no type file; use the "other" column of the weight table in `references/layers.md`

   Read `elements.md`, the project's `writing-guide.md` (the nearest one up from the document's folder) and the user's guide (`~/.claude/writing/writing-guide.md`) when they exist, as well. When they disagree, the project's guide wins over the user's guide, and the user's guide over the references.
2. **Run the scan.** `scan.py` prints findings (candidates to fix) and info (places to look). Decide for each finding: fix, or keep with the reason. It sees option labels, references by item number and figures without icons; nothing else. Zero findings is not a pass. It tells only contract from not-contract: the type from step 1 decides the rest. For a contract, check only that it was detected as one. It reads Markdown or text: for a deck or another file without a Markdown source (`.pptx`, `.docx`, PDF), run it on the text extracted from the file, and when no text can be extracted, say under "Not looked at" that the scan did not run.
3. **Ask each layer's question.** Read `references/layers.md` from the top and answer each layer's question, pointing at places in the document. A layer with no finding is normal: write in one line what you looked at to say so. A layer the weight table skips for this type is "skipped for this type".
4. **Look at the figures.** Text checks see neither overlaps nor figures that cannot be told apart. Render the built page (the HTML as the reader gets it, not a figure on its own), once whole to find the figures, then each figure at full size, no more than about 1500 px tall; two figures to compare, side by side in one image. The arguments after the output file are width and height; the whole render is 4000 px tall by default, and when its image ends before the page does, render it again taller. For a figure, add its top in pixels, read off the whole render, and the whole render's height when it was not 4000, so the page is laid out as it was there. When the document is not built yet (Markdown with figure files), build it the way the reader will get it; when you cannot, render each figure file alone and say under "Not looked at" that the page's styles were not checked. When the reader may use a phone, render at 390 px wide too; when nobody knows, say that the phone width was not checked.
   ```bash
   bash '${CLAUDE_PLUGIN_ROOT}/skills/doc-review/scripts/render.sh' <page.html> <whole.png>
   bash '${CLAUDE_PLUGIN_ROOT}/skills/doc-review/scripts/render.sh' <page.html> <figure1.png> 1200 900 1650
   bash '${CLAUDE_PLUGIN_ROOT}/skills/doc-review/scripts/render.sh' <page.html> <figure2.png> 1200 900 5200 8000
   ```
   Write the images to the session's scratchpad. Chrome does not start inside a command sandbox: run the script outside it when the session allows that. When the deliverable is a PDF or a CMS preview, open it the way the reader will. A figure that could not be rendered is reported as not looked at; never call it fine from its source.
5. **Hand over the sentence layer.** Only after the upper layers are fixed. Skip this step only when doc-flow's step 9 called this skill and said so: doc-flow runs the sentence skills itself, after this one. A review-only request that doc-flow passed on is not such a call; run this step. For Japanese, run `natural-japanese` from the natural-japanese plugin; for a contract, do not run it. When it is not installed, report "sentence layer not checked" and give the install commands: `/plugin marketplace add coji/natural-japanese`, then `/plugin install natural-japanese@natural-japanese`. For other languages, run a sentence skill when one is installed; otherwise report "sentence layer not checked". Never imitate a missing skill. Three word-level checks stay in this skill, because the sentence-layer plugin does not cover them: who acts decides the voice (layer 5), and words that make the reader stop or guess (layer 6). Raise them in those layers, not here.
6. **Report**, in the form below. Asked to review only: do not change the document. Asked to fix it: fix from the top layer down, then run step 2 again and give the counts before and after.

## Report

A review report is a document for a reader too. Fifty findings of equal weight leave the writer not knowing where to start, which is the problem this skill looks for. So split by weight:

- **Fix before sending**: at most about seven. Only what keeps the reader from getting the point, choosing, or reading it right. Upper layers weigh more. Findings from one cause are one row (ten references by item number are one).
- **Fix if there is time**: a separate table, one per layer if that helps.
- Every row gives the place and the fix, so the table alone tells the writer what to change where, and the rule it rests on.
- Checking sources is part of the review; asking for every checked source to be written into the document is not. Only sources that change the reader's decision belong in it.

Write the report in the user's language, in this form:

```markdown
## Verdict
Send as is, or fix first, in one sentence. The heaviest problem.

## Fix before sending
| Layer | Where | Problem | Fix | Rule |
|---|---|---|---|---|
| Structure | chapters 2, 5 | the delivery schedule is given twice, with different dates | one schedule in chapter 2; chapter 5 names it | layers.md 4 Structure |

## Fix if there is time
(the same columns)

## Ask the writer
What was not filled in by guessing; first the answers that change a finding.

## Scan
N findings (n fixed, m kept, with reasons). Info looked at.

## Layers with no finding
One line each: what was looked at to say so. "Skipped for this type" for a layer the weight table skips.

## Not looked at
Figures not rendered, a last version not at hand, sources not checked, layers not checked (the sentence layer when no sentence skill ran; when doc-flow called this skill, write "sentence layer: left to doc-flow"). Never write what was not looked at as if it was.
```

## When in doubt

- **The scan and the reader disagree: take the reader.** The checks come from documents that were sent back, but they do not fit every document. Keep a finding with the reason.
- **The type's rule and a general rule disagree: take the type's.** A contract repeats its defined terms; a periodic report keeps last time's column headings. The guides win over both, the project's over the user's.
- **Ask what only the writer knows**: whether the reader uses a name, whether an option is really open, where a number came from. Do not fill it in by guessing.
