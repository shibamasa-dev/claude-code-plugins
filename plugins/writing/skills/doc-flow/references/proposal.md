# Proposal

A document that asks an outside reader (a client, a manager, an approver) to decide: to adopt a plan, choose an option, approve a budget or start a project. Unlike `inform`, it does ask something of the reader, and says exactly what. Usual shapes: `problem-target` with a `compare` chapter inside it, or `compare` when the reader named the options themselves.

## What sends a proposal back

| The reader sends it back when | So |
|---|---|
| It reads like an essay: paragraphs explain what a figure or a table could show | Figures and tables carry the proposal; the prose of a chapter is its one-sentence point plus at most one or two sentences |
| The paragraphs were moved into table cells, and the table is now as hard to read as the text was | A cell holds one or two items. Moving text into a table is not a fix; cutting it is |
| The chapter list is long because each phase got its own chapter | Phases are not chapters; they are tables under headings inside the "how to proceed" chapter |
| Specs or architecture were cut for being too detailed, and an approver then asked for them | Specs stay, as a table, in a section or an appendix; architecture the reader already understands moves to an appendix but is not deleted |
| A screenshot does not say what it shows | One or two sentences above each image say which operation it shows and in what state |
| It lists "decisions you must make", including items for which no options were ever given | The first chapter lists only what you want to confirm, with your recommendation, and only for items whose options the proposal gives |
| It asks the reader for a standard they do not have | Recommend one and ask only for facts of how they work today (see "Readers with no standard of their own" in `argument-shapes.md`) |
| Verification results fill pages the reader did not ask for | A proposal does not report PoC findings; at most one short note says the design was checked |

## Outline

- `conclusion`: the option or plan you recommend, and what you ask the reader to decide, in one sentence. `would change if`: the fact about the reader that would change the recommendation (a budget limit, a constraint of how they work today, a cost found later).
- `conclusion chapter`: the number of the "Options compared" chapter, where the recommendation is argued; or 1 when the first chapter opens with the "what we want to confirm" table, which states it first.
- When the reader has no standard of their own for the topic, write it on the `reader:` line. The proposal then recommends one; it does not ask the reader to choose.
- Chapters, in the usual order. Merge or drop chapters the proposal does not need, but keep the order.

| Chapter | Role | Holds |
|---|---|---|
| Background and problem | `context`, or `analysis` with a claim when the problem needs evidence | the reader's situation and why it needs to change; may open with the "what we want to confirm" table (see Body) |
| Goal | `judgment` | the state the reader will be in, concrete enough to tell when it is reached |
| Overall picture | `information` | one figure of the whole: who and what is involved and how it fits together |
| How it works | `information` | the figures, flows and screenshots of how it runs, one per operation that matters |
| Options compared | `judgment` | every option side by side on the same criteria, running cost included, and the one recommended, with the reason |
| How to proceed | `information` | the phases, each as its own table under a heading, with what each needs and who does it |
| What we ask of you, and assumptions | `information` | what the reader decides or provides, and the assumptions the plan rests on, written as conditions |
| Appendix: specs, architecture | `appendix` | the "category / item / spec" table and the detailed architecture |

- Phases are not chapters. The structural check counts H2 chapters, so an outline with one chapter per phase makes every new phase a change of the argument. Give the phases H3 headings or table captions inside "How to proceed".
- Plan the figures here: the overall picture, one figure or screenshot per operation in "how it works", the options table, and a phase table per phase. Screenshots go in the figures list with the caption that will sit above them.

## Material

- The material is usually in hand (the design, the estimates, the screens), so the outline can be final at the first gate.
- Specs and architecture are kept even when the main reader already knows them: approvers and the people who build or run the plan read the appendix. Moving a section to the appendix is a decision about who reads it, not a cut.
- Verification results (PoC findings, test logs) are not material for the proposal. They go into their own report; the proposal says at most that the design was checked, in one line.
- Apply the deletion test to prose, not to specs: a paragraph whose point a figure or table already makes is deleted.

## Body

- Prose per chapter: the chapter's point in one sentence, then at most one or two sentences. Everything else is a figure or a table. The sentences above each screenshot and the one-line figure notes do not count toward this limit.
- A table cell holds one or two items. When a cell needs a sentence of explanation, the explanation belongs in the one-sentence point above the table, or the row belongs in another table.
- The first chapter may open with a table of what you want to confirm: "what we want to confirm / our recommendation / details" (the details column names the chapter that explains it). Call it what you want to confirm, not decisions the reader must make, and list only items for which the proposal gives options. The skeleton for the argument read (step 7) shows only a chapter's first paragraph and skips tables, so pass this chapter with `--full`.
- Options compared: one table with every option in a column and the same rows for each, including initial cost and running cost (per month or per year). The recommendation and its reason sit above the table in one or two sentences.
- Specs: a "category / item / spec" table, in a section of its own or in the appendix.
- Screenshots: one or two sentences above each image saying which operation it shows and in what state ("After the approver presses Approve: the request moves to the Done list"). Alt text is not seen in a rendered or printed document, so it does not count as the explanation.
- Figure notes are one line each. A note that needs more is part of the chapter's point, or the figure is the wrong one.
- What we ask of you: what the reader decides, by when, and the facts of how they work today that you need. Not a standard they do not have, and not a list of open questions you could answer with a recommendation. When the plan includes a prototype, build it on the recommendation and show it rather than asking first.

## Check

When rewriting a proposal, count the prose before and after and show both in the report to the user: `check` reports `prose-chars`; count prose lines by hand, as lines of running text outside tables, figures, code blocks and headings (a list item is one line). `prose-chars` skips only table rows that start with `|`, so give every table a leading `|` in both versions before comparing. Text moved into table cells is not a cut: when the prose falls but the cells grow by the same text, nothing was shortened.
