# Layers

Eleven layers above the sentence, read from the top. Each layer has a question, what to look at, and where the rule lives. The rules are doc-flow's references, shared with the writer: a finding cites the rule it rests on, so the writer and the reviewer read the same text. This file adds only what a reviewer asks and checks.

Paths: `elements.md`, `argument-shapes.md` and the type references (`research-report.md`, `proposal.md`, `blog-article.md`) are in `skills/doc-flow/references/` of this plugin. `contract.md` is in this skill's `references/`.

Layers marked (scan) are where `scan.py` prints something. Its output points at places to look; the answer comes from the question.

## Weight per type

| Layer | research report | proposal | contract | blog article | other |
|---|---|---|---|---|---|
| 1 Reader and purpose | heavy | heavy | look | look | look |
| 2 What is in it | heavy | look | skip | look | look |
| 3 Facts and sources | heavy | heavy | skip (legal review is another job) | light: numbers and quotes only | look |
| 4 Structure | look | heavy | inverted | look | look |
| 5 Paragraphs | look | look | skip | look | look |
| 6 Names | heavy | heavy | inverted | look | look |
| 7 How it is shown | heavy | look | skip | light | look |
| 8 Figures and tables | look | heavy | when it has figures | when it has figures | look |
| 9 Layout | look | look | look | look | look |
| 10 Agreement with other documents | heavy | when there is an earlier version | heavy (master agreement, schedules, specs) | skip | when there is an earlier version |
| 11 Stance | heavy | heavy | skip | light | look |

"Inverted" means the usual rule would cause an error: read `contract.md` before that layer. "Skip" is reported as "skipped for this type".

---

## What it says

### 1. Reader and purpose

**Who reads it, and what do they do after reading? Is that clear on the first screen?**

- From the lead alone, can the reader say what they are to do (decide, provide, know)? A request that sits only in a late chapter is found only by those who read to the end.
- Is there one place that gives the whole, and does it say the rest can be read as needed?
- Is space spent on what this reader will not do with the document?

Rules: the type reference's Outline and Body (the lead; the proposal's "what we want to confirm" table), `argument-shapes.md` (where the conclusion sits for the shape).

### 2. What is in it

**For each thing included, does the reader act differently because of it?**

- Results, not the inside story: how the work went, how a decision turned, internal quality work. "For reference", "in addition" and "also" paragraphs that change nothing are cut.
- A caveat that makes up for a wrong word: fix the word.
- Something the writer cut before and that came back. Cuts happen in drafts and leave no trace; ask the writer whether they kept a record.

Rules: the type reference's Material (the deletion test), `research-report.md` Periodic reports.

### 3. Facts and sources

**Can every firm statement name its source? Are what is decided, what is not, and what is recommended told apart?**

- Firm statements ("cannot", "not needed", "stays inside X") keep only what a source supports; what no source shows is written as "not found in the documents". No machine finds these: check them one by one, and ask the writer where a source is missing. Not every source checked goes into the document, only the ones that change the reader's decision.
- Numbers copied from notes are a starting point. Ask whether they were recounted from the data. Check that a breakdown adds up to its total and runs the right way.
- Every count says what it is a count of; numbers measured under other conditions are not set side by side.
- A summary that says "all four are supported", followed by a table with one row still open.
- Something decided shown as an option, or something open written or drawn as decided. A product not released, not tested or not priced says so next to its name, in text and in figures.

Rules: `elements.md` Citations and quotes, Numbers, units and dates, Open items, Figures (what is not decided yet).

### 4. Structure (scan)

**Does each chapter answer one question the reader has?**

- Axes of decision: list the axes the reader chooses along, and the chapters that treat each. An axis spread over three or more chapters is compared in one place, costs included. `labels_by_chapter` and `money_by_chapter` show where labels and amounts appear.
- `item_xref` lists references by item number ("5.1 の 2・3", "(4.2)"). Each sends the reader back to look; name what is there. A few chapter references (`chapter_ref`) are fine; many mean the structure is spread out.
- Chapters in the order the work was done read as a work log; cut them by the reader's questions instead.
- The same proper noun or number in two chapters means the same material twice; keep it in one.
- References run from the overview down to the detail, not back up. Plans, issues and requests sit in one place, not in both the overview and the detail.

Rules: `argument-shapes.md` (the shape's chapter order), the type reference's Outline (a proposal's Options compared; phases are not chapters), `elements.md` Headings (references to another section).

### 5. Paragraphs

**Can the point of each section be said in one sentence?**

- When it cannot, there are too many facts or the form does not fit them: make a table, or split the section.
- The first sentence after a claim-style heading goes on to what follows from it, not the heading again.

Rules: `elements.md` Headings, Paragraphs and emphasis. Word choice, word order and how each sentence reads belong to the sentence layer, not here.

### 6. Names (scan)

**One name per thing, one thing per name, in the reader's words?**

- `label_systems` appears when option labels come from two or more series. Labels stay with one axis; other axes get names.
- Similar words for different things ("shipment" and "dispatch"; 「出荷」 and 「発送」): before reading on, list every name of a thing in the document (components, data, records, places) with what it is and where it lives. Pairs with different meanings and similar words, and pairs with one meaning and different words, show up in the list.
- Internal names: list the main nouns and ask the writer whether the reader uses them. Neither a machine nor a first read can tell. Whatever the reader was given or sees on a screen is called what it says there.
- A word chosen earlier (in an earlier version, with the reader) is not changed without asking the writer.
- `count_words` lists words that depend on the number of options ("both", "2 案").

Rules: `elements.md` Terms and abbreviations.

### 7. How it is shown

**Does the reader have to match things up in their head?**

- Three or more facts with the same attributes are a table; the overview table comes first in its part, not at the end.
- A note outside a table that sends the reader back into it; a cell holding a paragraph; a rate with no count.
- The whole drawn twice to show one difference.

Rules: `elements.md` Lists, Tables, Figures, Numbers, units and dates.

---

## How it arrives

### 8. Figures and tables (scan)

**Can the reader take in each figure, and tell figures apart?**

Render the built page and look (SKILL.md step 4). `figure_no_icon` and `figure_similar` only point at figures to look at.

- One axis per figure: name what the boxes stand for, then ask of every box "is this one of those?". A box that is not belongs in another figure.
- Text over lines or boxes, text too small to read, arrows that cannot be followed.
- A legend or caption for every line style and color; the meaning survives black and white.
- Two similar figures: can the difference be pointed at within three seconds?
- What is not decided is drawn apart from what is; no line for a connection nobody confirmed; the recommended option visible from the figure.
- A component diagram that names products or services shows their official icons.

Rules: `elements.md` Figures, Data charts, Screenshots and clippings, Figure and table numbers.

### 9. Layout

**Do the structural marks show the structure of the content?**

- One H1, no skipped levels, numbers only where order matters, bold used the same way throughout.
- Every table row has the same columns in the rendered page; tables and figures hold at a phone's width when the reader may use one. Whether they do is the writer's to say; when nobody knows, report the phone width as not looked at.

Rules: `elements.md` Headings, Paragraphs and emphasis, Tables. `doccheck.py check` reports `heading-skip` when doc-flow wrote the document.

### 10. Agreement with other documents

**Do the frame and the words match the last version and the documents that go with it?**

- A periodic document keeps last time's column headings, columns and words.
- Last time's plans, requests and issues are each followed up: done, continuing, or withdrawn with the reason. One that silently disappears leaves the reader guessing.
- New rows look different from rows carried over.
- The overview and the detail, the body and its schedules, give the same numbers and names.

Rules: `research-report.md` Periodic reports. When the outline, the file name or the writer points to an earlier version, ask for it when it is not at hand, and report it under "Not looked at" when it stays missing.

### 11. Stance

**Read as the reader, does any sentence sound like an order, a push or an excuse?**

- The writer telling the reader what to decide, above all about the reader's own customers and partners. Ask how they handle such a case instead.
- Something the reader is to do, written in the writer's plan ("you will ..."). Requests go where requests go.
- Requests (do something) mixed with questions (tell us something).
- Questions the writer could answer by looking it up; requests for something the writer has not checked yet.
- Internal words, internal circumstances, or what must not leave (another client's name, internal ratings).

Rules: `proposal.md` What we ask of you, `argument-shapes.md` Readers with no standard of their own, `research-report.md` Periodic reports, `elements.md` Screenshots and clippings (what must not leave).
