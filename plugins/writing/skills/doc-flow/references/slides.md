# Slides

A deck: slides shown in a talk or a meeting, and often shared afterwards to people who were not there. The kinds differ by purpose (Kinds, below), and the purpose decides where the conclusion goes. A deck is read one slide at a time, so each slide carries one point the reader can take in at a glance, and a deck that will be shared is read without the speaker.

## What sends a deck back

| The reader sends it back when | So |
|---|---|
| A slide's title names a topic ("Survey results") and the point is left to the speaker | Each slide's title is its claim ("Half of the leaks start from shared passwords"); what was measured goes in a smaller line under it or on the chart (Data charts in `elements.md`) |
| A shared deck makes no sense without the talk | When the deck will be shared, each slide says in its own text what the speaker would have said; speaker notes are not read by those who get the file |
| Slides are paragraphs on a background | One point per slide: its claim, then a figure, a chart or a few short lines. What does not fit is another slide or the appendix |
| A figure is shown and the audience looks at the wrong part | One line under the figure says what to read from it, and emphasis is kept for that part (Figures in `elements.md`) |
| A decision deck tells the story first and the ask comes on the last slide | In a decision deck the conclusion and the ask come first (Kinds) |

## Outline

- `type: slides`. Pick the kind first (Kinds), then the shape and the conclusion chapter it gives.
- Chapters are the sections of the deck (the parts of the talk), not single slides: a deck of thirty slides may have five chapters. Each chapter's claim is what its slides together establish. Adding or dropping a slide inside a section is not an argument change; adding or dropping a section is.
- Figures and charts are planned per section, as for any type; most decks need them. A deck that is text only (an agenda for a meeting, a list of questions for a workshop) proposes `figures: none (<reason>)` at the gate.

### Kinds

| Kind | Shape | Where the conclusion goes |
|---|---|---|
| Conference talk | `argue`, or `inform` for a talk that only shares what was learned | may build to it and state it in the last section, since the audience stays to the end; when the deck will be shared, each slide still reads on its own |
| Internal decision deck | `compare` or `problem-target` | the first section: the conclusion and what is asked of the meeting, then the reasons |
| Client proposal deck | as `proposal.md` gives | as `proposal.md` gives: its chapters, its options compared, its "what we ask of you". Read `proposal.md` as well; this file adds only the slide form |
| Training | `inform` | none; the sections are the steps, each with an exercise or a check the learner does before moving on |

Building to the conclusion fits a talk only. A report or a proposal turned into slides keeps the conclusion where its own type puts it, because its reader decides from the first pages.

## Material

- Gather per section claim, as for any type. A client proposal deck takes its material as `proposal.md` says; a training deck needs the exercises and their answers checked by doing them.
- What the speaker will say but the slide will not is material too: note it per slide in `material.md`, and move into the slide text whatever a reader of the shared deck would need.

## Body

The document doc-flow checks is the deck's text in Markdown: one H2 per section, then one H3 per slide with the slide's title, its text, and the figure or chart planned for it. Steps 6 and 7 read this file; the built deck is looked at in step 8.

- A slide title is a claim the reader can take away; a section title page may name the topic.
- On each slide, the main statement is large and the supporting detail (how, the conditions, the source) smaller or set apart, so a reader who skims the titles and main lines still gets the argument (Paragraphs and emphasis in `elements.md`).
- Parallel items (three measures, three options) get the same frame: the same layout, in the same order, on one slide or on slides that look alike, so the reader can compare them.
- Items named on an overview or agenda slide keep the same names on their own slides and on the summary slide.
- The last slide of a section may raise the question the next section answers ("So where does the time go?"), when the link is not obvious.
- Numbers carry their caveats on the slide, not only in the talk (Numbers, units and dates in `elements.md`), and sources sit on the slide that uses them, precise enough to find.
- An appendix holds the detail someone may ask for (the full table, the method); the main slides do not.

## Build

Hand the approved outline and the slide text to a slide-building skill when one is installed (one that makes a `.pptx`, Google Slides or HTML slides). That skill is optional and not part of this marketplace. When none is installed, deliver the outline and the slide text in Markdown, and say in the report that no deck was built. Never draw a chart by hand on a slide: charts come from the data, as step 4 says.

## Check

After the structural check (step 6):

- The kind was chosen and the conclusion sits where the kind puts it.
- Read only the slide titles, in order: they tell the argument.
- When the deck will be shared, each slide makes sense without the speaker.

## Short documents

A deck of about ten slides or less may carry `size: short` in its outline. It may skip step 7, the argument read by another model; the gate, the structural check, the look at the built deck and the check skills still run. Leave the line out when the deck asks the reader to decide something they cannot undo, or when it was sent back before for its argument.
