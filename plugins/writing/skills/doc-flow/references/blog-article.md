# Blog article

A long-form article for public readers: a tech blog post, an essay, a how-to, a release explainer, a log of what was tried, an introduction to your own tool, a roundup of know-how. Nobody asked for it, so the reader decides in the first screen whether to keep reading, and leaves when a section does not answer something they care about. Not for short public posts (X, an announcement in one post): those have no chapters to plan; use the `social-post` skill of this plugin.

The article kinds, the per-section plan and the page rules are adapted from [minorun365/minorun-blog-skill](https://github.com/minorun365/minorun-blog-skill) (Apache-2.0), rewritten in English, generalized and fitted to doc-flow's outline, figure plan and checks. The upstream NOTICE and the license text are in the plugin's `THIRD-PARTY-NOTICES.md`.

## What sends an article back

An editor, a reviewer, or the author reading the draft sends it back; after publishing, readers do it by leaving.

| It is sent back when | So |
|---|---|
| It follows the order things were researched or built, not the reader's problem | The article runs: the reader's problem → what was done → what happened → the current way and what the reader gets (see Outline) |
| A section answers nothing the reader asked | Every chapter's claim names the reader's problem it answers; a chapter whose plan cannot be filled is cut |
| A how-to, a release explainer or a tool introduction tells in text what a screen, an output or a figure would show | Figures, screenshots and real examples are planned per chapter in the outline. An essay or a log told as a story may be text only (see Outline) |
| What it reports cannot be checked: no log, no number, no link to the real thing | Each chapter cites a real source and says where it lives |
| It speaks for someone: opinions or promises in the name of a person who did not give them | The narrator is decided before the outline (see Narrator) |
| It ends with a "Summary" that repeats the article | The close is the next step or a call to the reader, not a recap |

## Narrator

Before the outline, decide whose name the article is published under: the user's, a team's or organization's, or an agent's. Ask when it is not clear. Write it on the outline's optional `narrator:` line with where the voice comes from, so the user sees it at the gate. It is not part of the approval hash: a change after the gate goes under "Changes after approval" and into the final report.

- The voice comes from the user's own voice file or voice skill, or from the `## Voice` section of the project's `writing-guide.md`. When there is none, write plainly and say in the report that no voice was given.
- Under a person's name: write in their voice, in the first person. Never write opinions, plans or commitments for a named person who did not give them; mark them as points to confirm with that person.
- Under another name (a team, an agent): the person is named in the third person, and the same rule holds: only what they said or did, from a record.
- Whether to say that the article was written with AI is the named author's decision. When they say so, one line at the top of the body; no closing line that sums up who wrote what.

## Outline

- `question`: the reader's problem or wish the article answers, in their words ("my agent loses context after a long session"), not the topic.
- `reader`: the target readers, concrete enough to know what they already know ("engineers who already run Claude Code daily").
- `after reading`: what they can do then ("set up the hook in their own repo in ten minutes").
- `scope`: what the article covers and what it leaves to links.
- `conclusion`: the article's claim, or the current way the reader gets; `inform` goes without. `would change if`: what would make the claim wrong.
- `shape` and `conclusion chapter`: from the kind (table below).
- `narrator`: see Narrator.
- `figures`: an argument or essay, and a trial-and-error log told as a story, are normally text only. Propose `figures: none (<reason>)` for them, so the user decides it at the gate; the other kinds plan their figures, screenshots and real examples.

Articles built on the writer's own work run in this order: the reader's problem → what was done → what happened → the current way and what the reader gets. Not the order things were researched, and not the order of the parts the writer has. The kinds below keep that order where it applies.

### The three-line plan per chapter

For an article with three or more chapters, each chapter gets three lines before drafting. Lines 1 and 3 are written in the outline, before the gate; line 2 may be a planned source there ("the session log of the failing run") and is confirmed per chapter in step 3, after the gate, like any material. They live in the outline and in `material.md`, not in a separate file:

| Line | Where it goes |
|---|---|
| 1. The reader's problem this chapter answers | the chapter's claim, the third field of its line under Chapters, for every role, `information` included: "readers who hit the token limit learn which files to drop first" |
| 2. The real source it cites and where it lives (an issue, a PR, a log, a screen, where a number comes from) | a `## Clippings` entry when it is embedded; otherwise a line under the chapter in `material.md` |
| 3. How it is shown: a figure, a table, a real example, a screenshot | a `## Figures` or `## Clippings` entry for the chapter; a table or code example is noted in `material.md`. Prose only: the reason, in `material.md` |

For `analysis` and `judgment` chapters the claim stays one that could turn out wrong, worded as the answer to the reader's problem ("most context loss in long sessions comes from decisions never written down"); only `context` and `information` chapters carry a plain "the reader learns ..." line.

A chapter for which lines 1 and 3 cannot be written at the outline answers nothing the reader asked, or has nothing to show: drop it before the gate. A chapter whose source cannot be confirmed in step 3 either lacks material or is not needed: find the material, or cut the chapter, which changes the outline and goes back to the gate. Keep the claim column to one line; the outline reads everything after the second `|` as the claim.

Screenshots of your own runs are clippings too (see Screenshots and clippings in `elements.md`).

### Kinds and their skeletons

Pick the kind first, then build the outline on its skeleton.

| Kind | Shape | Conclusion chapter |
|---|---|---|
| Argument or essay | `argue` | the chapter that states the claim |
| How-to (hands-on) | `inform` | none |
| Release or update explainer | `inform` | none |
| Trial-and-error log | `consult` | the last chapter (the current way) |
| Introducing your own tool or OSS | `inform` | none |
| Know-how roundup | `inform`, with `compare` chapters inside | none |

**Argument or essay** (`argue`). The title states the subject or the claim.

1. The problem | `context` | the reader's situation that makes the claim matter; one or two paragraphs, no long preamble
2. The claim | `judgment` | the claim, stated so it could be wrong
3. How it works, or why | `analysis` | the mechanism or the evidence
4. Trade-offs and objections | `analysis` | the strongest objection and where the claim does not hold
5. What it changes in practice | `judgment` | what the reader does differently

A short close without a moral, in the last chapter, not a chapter of its own.

**How-to** (`inform`). The lead says in one or two sentences what the reader can do after it and how long it takes.

1. Before you start | `information` | what is needed, including the steps people trip on (creating an account); costs up front, as a note with an estimate, when a step is billed
2. One chapter per stage | `information` | numbered steps; say when a default can be left as it is; where people get stuck, the error message and the fix, inside that step
3. Clean up | `information` | the resources to delete

What the thing is gets one or two lines and a link, not a chapter.

**Release or update explainer** (`inform`).

1. What was announced | `information` | a link to the official announcement and its date; a short recap for new readers, with a link
2. One chapter per change you picked | `information` | what changed → where it helps. Say at the start that the article covers only these, not all of them
3. What running it showed | `analysis` | what you found by trying it, with the output or the screen

Explain each change as problem → what changed → what it solves. A before/after figure placed first gives the answer before the reader knows the question.

**Trial-and-error log** (`consult`).

1. What I wanted to do, and the situation | `context` | the reader's problem in the writer's case. After an opening scene, this chapter first finishes the scene, because what happened next is what the reader is waiting for; the background comes in where the story needs it. An opening that stops at "the agent said the file had never existed" goes on to what the log showed, and only then says how long the project had run
2. What I tried and what happened | `analysis` | one chapter per turn of the story, written as cause and effect: "I saw this, so I thought A; it did not fit that result, and I found B I had missed". Failures stay in
3. The current way | `judgment` | what works now, what has happened since the change, and what the reader gets from it. What happened since comes from the records ("in the two weeks since, it came back once"); when nobody has looked, say that it is not known yet, because a fix told without its result reads as one that worked

**Introducing your own tool or OSS** (`inform`). The aim is to get the reader to the repository; the article is a sign that condenses it, not its manual.

1. What I published | `information` | one sentence, the link, and one image of the whole
2. What is in it | `information` | a small table and a sentence
3. How to try it | `information` | one sentence a reader can give an agent, with the repository URL
4. One chapter per principle, up to four | `analysis` | a principle that holds for anyone's work; drop the ones that are only the writer's taste

**Know-how roundup** (`inform`). The lead says where the writer stands, in one or two sentences.

1. The basic way of thinking | `judgment` | the idea the rest follows from
2. One chapter per topic | `information` | numbers and failures from experience, concrete; a comparison is a small table and a one-line verdict ("to try it lightly, A; for real work, B")

## Material

- Experience is written from records (logs, issues, commits, screens), not from memory. A detail filled in by guess is marked as a point to confirm with the author, not written as fact.
- A time taken says whether the whole time was spent on the task.
- Counter-evidence: for `argue`, the strongest objection is part of the outline; for a log, the turns that failed stay in.

## Body

The form of paragraphs, images, screenshots, code and links follows `elements.md`; the rules below are about where they go and how much of them an article has.

- Open from the reader's situation (a common problem, a recent change), or with a teaser: the result, a number, a scene or a question that makes the reader want the rest. Either way the reader's problem is named within two paragraphs after the teaser. Once the problem or situation is stated, one sentence may say what the article covers or what the reader will get ("This article shows how we ..."). An opening that leads with that announcement ("In this article I will introduce ..."), or spends more than that one sentence on it, is not allowed.
- In a how-to, a release explainer and a tool introduction, a figure, screenshot, code block or link card appears within the first screen. An essay or a log told as a story may run on text: its figures sit where they show something the text cannot, not after a count of paragraphs.
- A table only where the reader compares or scans items with the same attributes (tools, options, settings, versions, the parts of your own tool). A chronological story, the turns of a trial-and-error log and case narratives stay prose: a table drops the cause and effect that carries them.
- No three short chapters in a row without a figure or a table, except in an essay or a log told as a story; merge short ones into their neighbors.
- No two link cards in a row: split the explanation and put one card after each part.
- Notes and preconditions sit at the end of the chapter they apply to, not collected at the end of the article.
- No mechanical "Summary" chapter. The close is the next step, or a call to the reader.
- Numbers sit in the chapter about the work they measure.
- Parallel items (three tools, three settings, three principles) are laid out in the same frame: the same sub-headings or table rows in the same order for each, so the reader can compare them.
- Items named in the lead or an overview table keep the same names in their own chapters and in the close; a reader scrolling for a name they were given should find it.
- Where the next chapter answers a question, the end of the current one may raise it ("So where did the missing context go?"), when the link is not obvious. A device, not a pattern for every chapter.
- Experience in the past tense; the evaluation of the thing in the present tense.

## Check

After the structural check (step 6), before the argument read:

- The narrator was decided and shown at the gate with the outline, and the draft follows it; nothing is said for a named person who did not say it.
- Every chapter of an article of three or more chapters has its three lines, or was cut.
- The kind was chosen and its skeleton followed; the article runs in the reader's order, not the research order.
- The lead reaches the reader's problem within two paragraphs, not counting a teaser before it; if it says what the article covers, that is one sentence at most and comes after the problem or situation; in a how-to, a release explainer or a tool introduction, a figure, screenshot, code block or link card comes within the first screen.
- Each chapter moves the article on; no chapter only repeats an earlier one.
- Technical claims are specific enough to be checked: versions, commands, numbers.
- The article has enough context to be read months later: dates, versions, links.
- The close is not a summary.

## After publishing

- Copy back every change made in the platform's editor, so the source file is the article readers see. Without this, the next revision starts from text nobody published.
- Record the published URL and the date with the article, and mark it as published. The project names the fields, in its `writing-guide.md` (Document metadata in `elements.md`) or in its other instructions, such as `CLAUDE.md`; when it names none, ask the user or propose them.

## Short documents

An article of about two pages or less may carry `size: short` in its outline. Its checks come down to one read of the full text and the sentence check, since on a text this short several readers find much the same things:

- Step 7, the argument read by another model, is skipped.
- In step 9, one new subagent runs `doc-review` on the full text, with the outline and `material.md` at hand. The same read covers the argument row: whether each chapter supports the conclusion, and whether the body states the conclusion more strongly than the outline or the material does. `critical-thinking` is not run on top of it.
- The sentence check runs last, as for any article.

The gate, the structural check and the look at the rendered page still run. Leave the line out when the article asks the reader to decide something they cannot undo, or when it was sent back before for its argument.
