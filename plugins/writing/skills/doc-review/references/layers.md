# Layers

Eleven layers above the sentence, read from the top. Each layer has a question, what to look at, and where the rule lives. The rules are doc-flow's references, shared with the writer: a finding cites the rule it rests on, so the writer and the reviewer read the same text. This file adds only what a reviewer asks and checks.

Paths: `elements.md`, `argument-shapes.md` and the type references (`research-report.md`, `proposal.md`, `blog-article.md`, `slides.md`) are in `skills/doc-flow/references/` of this plugin. `contract.md` is in this skill's `references/`.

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
| 8 Figures and tables | look | heavy | when it has figures | look | look |
| 9 Layout | look | look | look | look | look |
| 10 Agreement with other documents | heavy | when there is an earlier version | heavy (master agreement, schedules, specs) | skip | when there is an earlier version |
| 11 Stance | heavy | heavy | skip | light | look |

"Inverted" means the usual rule would cause an error: read `contract.md` before that layer. "Skip" is reported as "skipped for this type". A slide deck takes the proposal column when it is a client proposal deck and the "other" column otherwise.

---

## What it says

### 1. Reader and purpose

**Who reads it, and what do they do after reading? Is that clear on the first screen?**

- Take the shape from the request before reading the layout: the outline's `shape` when there is one, otherwise what the reader asked for (a reply to a consultation is `consult`, even when it lays out options the writer brought in; a choice between options the reader named is `compare`). Review against that shape. A document laid out as another shape is a finding, not the shape to review it against: a reply to a consultation that opens with its recommendation, unless the reader's block asks for the answer first, or that asks the reader questions where the answer should be.
- From the lead alone, can the reader say what they are to do (decide, provide, know)? A request that sits only in a late chapter is found only by those who read to the end.
- Is there one place that gives the whole, and does it say the rest can be read as needed?
- Is space spent on what this reader will not do with the document?
- A blog article may open with a teaser (the result, a number, a scene, a question) before the reader's problem. That is not a finding; a problem not reached within two paragraphs after the teaser is. Once the problem or situation is stated, one sentence saying what the article covers or what the reader will get is not a finding either; an opening that leads with that announcement, or spends more than that one sentence on it, is.

Rules: the type reference's Outline and Body (the lead; the proposal's "what we want to confirm" table; the blog article's opening), `argument-shapes.md` (pick the shape by the request; where the conclusion sits for the shape).

### 2. What is in it

**For each thing included, does the reader act differently because of it?**

- Results, not the inside story: how the work went, how a decision turned, internal quality work, unless this reader works from it. "For reference", "in addition" and "also" paragraphs that change nothing are cut. So is a chapter lead that announces what the chapter will do instead of doing it ("This chapter explains ..."); a blog article's one sentence after the reader's problem (layer 1) is not a finding.
- A section that the document's own stated scope excludes (a phase plan or schedule in a spec that says it describes only the current configuration): ask the writer to move it to the document it belongs to, or to widen the stated scope.
- A pointer to a page on another matter, there only because both came up at the same time: cut it, and send the other page on its own. A pointer to a page the reader needs for this document's question is not a finding.
- A caveat that makes up for a wrong word: fix the word.
- The same question for what is inside a figure: something this reader takes for granted, or that does not bear on what the figure is there to show, is cut from it.
- Something the writer cut before and that came back. Cuts happen in drafts and leave no trace; ask the writer whether they kept a record.

Rules: the type reference's Material (the deletion test), the outline's `scope`, `elements.md` Paragraphs and emphasis (a chapter opens by doing it), Links (a pointer to another document), What goes into a figure, `research-report.md` Periodic reports.

### 3. Facts and sources

**Can every firm statement name its source? Are what is decided, what is not, and what is recommended told apart?**

- Firm statements ("cannot", "not needed", "stays inside X") keep only what a source supports; what no source shows is written as "not found in the documents". No machine finds these: check them one by one, and ask the writer where a source is missing. Not every source checked goes into the document, only the ones that change the reader's decision.
- Numbers copied from notes are a starting point. Ask whether they were recounted from the data. Check that a breakdown adds up to its total and runs the right way.
- Every count says what it is a count of; numbers measured under other conditions are not set side by side.
- A summary that says "all four are supported", followed by a table with one row still open.
- A number the argument rests on that reads stronger than it is: a mean pulled up by a few large values, an estimate whose method is unknown, a unit or definition that changes across the series, partial data (a year in progress) drawn like final data, categories left out of a chart. Raise it when a reader would take the number as firmer than the source allows; say what to state next to it.
- A source named in the sentence counts as attributed; do not ask for its name again. Ask for the page, section or table only when the number decides something for the reader (a cost, a threshold, the figure the argument rests on).
- The facts about the reader's own organization, often in a chapter on the current situation that carries no citations: for each, what it rests on, in the text, in `material.md` or from the writer. Wording that goes further than its basis is a finding; a basis that is nowhere to be seen is a question for the writer. A fact whose source is given and that goes no further is not a finding.
- Something decided shown as an option, or something open written or drawn as decided. A product not released, not tested or not priced says so next to its name, in text and in figures.

Rules: `elements.md` Citations and quotes, Numbers, units and dates, Data charts, Open items, Figures (what is not decided yet).

### 4. Structure (scan)

**Does each chapter answer one question the reader has?**

- Axes of decision: list the axes the reader chooses along, and the chapters that treat each. An axis spread over three or more chapters is compared in one place, costs included. `labels_by_chapter` and `money_by_chapter` show where labels and amounts appear.
- `item_xref` lists references by item number ("5.1 の 2・3", "(4.2)"). Each sends the reader back to look; name what is there. A few chapter references (`chapter_ref`) are fine; many mean the structure is spread out.
- Chapters in the order the work was done read as a work log; cut them by the reader's questions instead.
- The same proper noun or number in two chapters means the same material twice; keep it in one.
- References run from the overview down to the detail, not back up. Plans, issues and requests sit in one place, not in both the overview and the detail.
- Parallel items (three measures, three options) laid out in different frames (other sub-headings, another order, one as a table and one as prose), so the reader cannot compare them: lay them out in the same frame.
- A question that ends a chapter and that the next chapter answers is allowed, not required. Its absence is not a finding; a chapter whose link to the next the reader cannot see may be pointed out, with such a question as one fix.

Rules: `argument-shapes.md` (the shape's chapter order), the type reference's Outline and Body (a proposal's Options compared; phases are not chapters; parallel items; a question that leads to the next chapter), `elements.md` Headings (references to another section).

### 5. Paragraphs

**Can the point of each section be said in one sentence?**

- When it cannot, there are too many facts or the form does not fit them: make a table, or split the section.
- The first sentence after a claim-style heading goes on to what follows from it, not the heading again.
- Who acts: where a person's action and what the system does next are told together, a person's deliberate action in the passive (「金額が確定される」 where the person confirms it), or the system's own step written as if someone did it, hides where the reader acts and where they wait. Raise it where the reader could take a step for automatic or miss one they must take.
- The main line and its detail at the same weight, so a reader who skims cannot find the main line: set the how smaller or apart.

Rules: `elements.md` Headings, Paragraphs and emphasis, Sentences. Word choice, word order and how each sentence reads belong to the sentence layer, not here, except who acts (above) and the two kinds of words in layer 6, which the sentence-layer plugin does not cover.

### 6. Names (scan)

**One name per thing, one thing per name, in the reader's words?**

- `label_systems` appears when option labels come from two or more series. Labels stay with one axis; other axes get names.
- Similar words for different things ("shipment" and "dispatch"; 「出荷」 and 「発送」): before reading on, list every name of a thing in the document (components, data, records, places, teams, sites) with what it is, where it lives and how it relates to the other names in the list (a site and the team that runs it, a product and its maker). Pairs with different meanings and similar words, and pairs with one meaning and different words, show up in the list; so do related names whose relation the document never states.
- A name that claims more than the thing it names ("platform" for one script, "system" for a shared spreadsheet, "automatic" for a step someone runs, "all" for a sample): ask the writer whether the thing is that. When it is not, the plain name.
- Internal names: list the main nouns and ask the writer whether the reader uses them. Neither a machine nor a first read can tell. Whatever the reader was given or sees on a screen is called what it says there.
- A word chosen earlier (in an earlier version, with the reader) is not changed without asking the writer.
- `count_words` lists words that depend on the number of options ("both", "2 案").
- Items named in an overview (the lead, a summary table, an agenda slide) that come back under other names in their own chapters or in the summary.
- Words a business document rarely uses, which make the reader stop and translate (「導出」「表出」「退行」 and the like), where a plain word says the same. The examples in `elements.md` Sentences are examples, not a list to match. A term established in the reader's field stays.
- Words that leave the reader to guess what is meant (「適切に」「様々な」 and the like). Raise one where the reader would have to guess what to do; the fix says what to do and how. "Important" (「重要」) gets its reason, or goes.
- Neither of these two word checks applies to a contract (`contract.md`, What not to flag).

Rules: `elements.md` Terms and abbreviations, Sentences (the two kinds of words); the type reference's Body (names kept from the overview).

### 7. How it is shown

**Does the reader have to match things up in their head?**

- Three or more facts with the same attributes are a table; the overview table comes first in its part, not at the end. In a blog article, ask for a table only where the reader compares or scans items with the same attributes.
- Case narratives and a chronological story stay prose in every type. Ask for an overview table of cases only where the reader compares the cases on the same attributes.
- A note outside a table that sends the reader back into it; a cell holding a paragraph; a rate with no count.
- The whole drawn twice to show one difference. A before/after pair of screenshots, the same crop with the difference marked, is not this.

Rules: `elements.md` Lists, Tables (case narratives), Figures, Screenshots and clippings (before/after pairs), Numbers, units and dates; `blog-article.md` Body (tables).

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
- A figure or chart whose point the reader would miss: no line saying what to read from it, a chart title that only names what was measured where the chapter needs its claim, or emphasis spread over everything so nothing stands out. Raise it only when the point is not obvious from the figure itself.
- In every type, what goes into a figure, asked in both directions:
  - Text or a table that leaves the reader to draw it in their head (an order with several actors or a branch, a difference, what contains what): ask for the figure, and name what its shape shows and what goes into it as a note. One actor's straight sequence in a numbered list is not a finding, nor is a table the reader looks values up in, an approved `figures: none (<reason>)` or a story told as one.
  - Sentences or table rows next to a figure that say what it already shows: cut them, and keep what they say beyond it. A number, a condition or the meaning of a mark that the reader needs at a spot in the figure and finds only in the text: put it there.
- Marked screenshots: the numbers match the steps in the text, the marks share one style and do not hide what the reader must see, and the original is not retouched.
- An embedded slide or page: read the page as if the frame were blank. What to look at in it, the title, the link and the source are still there in the text next to it. `render.sh` opens the page from disk, where a frame that works on the web can stay blank: before calling the embed broken, or fine, look at the page the way the reader will get it (served over HTTP for a web page, opened from disk for a file that is handed over). When nobody says how it is delivered, report that under "Not looked at".
- Excerpts of sources can be told from the writer's own figures and screenshots at a glance, set off the same way throughout. Any way that does this will do.
- In a blog article, text before the first figure is not counted. In a how-to, a release explainer or a tool introduction, check that a figure, screenshot, code block or link card is on the first screen. Otherwise ask for a figure only where it would show something the text cannot (a step of a how-to, a screen, an output); an essay or a log told as a story may run on text.

Rules: `elements.md` What goes into a figure, Figures, Data charts, Screenshots and clippings, Figure and table numbers; `blog-article.md` Body; `slides.md` Body.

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
- In a report (a research report, a reply to a consultation, `inform`), a chapter of questions to the reader: turn each into a stated condition and what follows from each case. Only a fact the reader alone can give, and the next step needs, is asked, once, where requests go. A periodic report's table of questions and a proposal's "What we ask of you" are such places, not findings.
- What this reader must not see (another client's name, ratings of people or companies). For a reader outside the company, internal words and internal circumstances as well; a reader inside it may know the words and need the circumstances.

Rules: `proposal.md` What we ask of you, `argument-shapes.md` consult, inform and Readers with no standard of their own, `research-report.md` Periodic reports, `elements.md` Screenshots and clippings (what must not leave).
