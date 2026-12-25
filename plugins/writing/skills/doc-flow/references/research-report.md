# Research report

A report that answers a question from an outside reader (a client, a manager, another team) with material gathered for it. Usual shapes: `consult` when the reader asked a question, `compare` when they named options (options the writer brings in to answer a question keep it `consult`), `inform` when they asked to be kept up to date.

## What sends a report back

| The reader sends it back when | So |
|---|---|
| There is no line of argument: the conclusion stands alone in one chapter and the chapters before it do not lead there | Every chapter states a claim that makes the conclusion more likely, in the order of the shape |
| It is text only: no figures, no clippings from the sources | Figures and clippings are planned in the outline, before writing, except for the text-only kinds under Outline |
| Only material that supports the writer's claim is there | The gate approves a provisional conclusion, not a fixed one; counter-evidence is looked for per chapter, and material may change the conclusion |
| A quota ("at least 3 weaknesses") dragged in material irrelevant to the reader | Material is kept when its conditions hold for the reader's; a count that cannot be met that way is answered with the reason |
| Cases come from organizations of a very different scale | Cases are chosen by how close their conditions are to the reader's |

The number of tables and the length are not targets; they do not decide whether a report is accepted.

## Outline

- One consultation per document. Two questions the reader raised in the same meeting get two documents, each with its own outline, not one document with two parts: each question has its own reader decision, conclusion and material, and a report in two parts has no single line of argument. Whether one points to the other: Links in `elements.md`.
- The question, the reader and what they do after reading come from the request and from the reader's block in `writing-guide.md`. When the reader's organization has no standard of its own for the topic, the report recommends one instead of asking the reader to choose (see "Readers with no standard of their own" in `argument-shapes.md`).
- The conclusion is provisional; `would change if` names the finding that would overturn it, so step 3 knows what to look for.
- Analysis and judgment chapters state a claim that could be wrong, not a topic ("Most leaks at this size start from shared passwords", not "Leak causes").
- Plan figures and clippings here, each tied to the chapter claim it supports. A research report usually needs one figure of the reader's current situation, one figure per finding that carries the argument (a comparison, a trend, a flow), and a clipping of each source a key number comes from (a screenshot of the page or table; see Screenshots and clippings in `elements.md`).
- Text-only kinds: a written reply to a consultation of a page or two, sent as a letter or a memo; a short note whose content is a few numbers in a table; a periodic report whose topics are each a sentence and a table. These are normally read as text. Propose `figures: none (<reason>)` in the outline, so the user decides it at the gate; a report that compares options, shows a trend or describes a flow still plans its figures.

## Material

- Gather per chapter claim, after the gate. Material that does not bear on any chapter's claim is left out, however good it is.
- Counter-evidence: for each chapter, look for evidence against its claim. Keep it when the conditions under which it holds (size, industry, constraints, period) apply to the reader's; note what was discarded and why in `material.md`. A count asked for in the request ("at least 3") is met with material that applies, or the report says why it was not met.
- Cases from other organizations: prefer ones whose conditions are close to the reader's. A case from a very different organization is used only for a point that does not depend on the difference, and the difference is stated.
- Deletion test for every paragraph: if deleting it would leave no hole in the reader's decision, understanding or verification, delete it.
- When the material contradicts a claim or the conclusion, change the outline and go back to the gate.

## Body

- The lead says what the report answers and for whom; in `consult` it does not state the recommendation unless the reader's block says they want the answer first.
- As a rule each chapter opens with its claim, then the figure or clipping that shows it, then the text that explains it. A chapter that needs background before its claim can make sense may start with the background.
- Tables, figures and clippings take the form `elements.md` gives (a table is for what the reader compares).
- Material that supports the report but does not carry the argument (method, full data, long lists) goes to an appendix.
- Parallel items (three findings, three cases, three measures) are laid out in the same frame: the same sub-headings, rows or kind of figure, in the same order for each, so the reader compares them without rebuilding the comparison in their head.
- Items named in the overview keep the same names in their own chapters and in the summary, so a reader who looks for the name they were given finds it ("shared passwords" in the overview stays "shared passwords" in chapter 3, not "credential reuse").
- Where the next chapter answers a question, the end of the current one may raise it ("Then why do small offices leak more?"), so the reader sees why the next chapter follows. Use it where the link is not obvious, not at the end of every chapter.

## Periodic reports

A progress or status report the reader gets every week or month, usually `inform`. The reader compares it with the last one, so keeping the frame matters more than any one issue reading well.

- Each topic: its conclusion in one sentence, two or three sentences after it, a table when needed.
- What goes in: what can now be done, the numbers reached (recounted from the data, with what they are a count of), what the reader needs to do, issues and risks, next plans. What stays out: how a fault was fixed, how the checks were run, how a decision turned, internal quality work (unless the reader works from it). Results only.
- One page of overview, then the detail. Plans, issues and requests sit only in the overview; the detail holds facts and results and does not point back up.
- Requests (the reader does something) and questions (the reader tells you something) are separate tables. A request goes out only once you have checked what it asks; until then the progress says "being checked".
- Last time's column headings, columns and words stay. A change is agreed with whoever owns the report first.
- Last time's plans, requests and issues are each followed up: done, continuing, or withdrawn with the reason. None disappears silently. New rows look different from rows carried over.
- A number measured differently from last time is not compared with last time; say in one line that it cannot be.
- Your plans hold only what you will do; what the reader is to do goes under requests.
- Before writing, ask the owner about what happened outside the files since last time (visits, meetings, what was received, what was agreed): it is in no material and otherwise ends up blank or guessed.

## Short documents

A report of about two pages or less may carry `size: short` in its outline. It may skip step 7, the argument read by another model; the gate, the structural check, the look at the rendered page and the check skills still run. Leave the line out when the report asks the reader to decide something they cannot undo, or when it was sent back before for its argument.
