# User guide

A document an outside reader follows with the product in front of them: an installation guide (done once) or an operating manual (used each time the work is done). The reader wants to finish the task and get back to their own work, so anything that is neither a step nor needed to get a step right is in their way. Usual shape: `inform`.

## What sends a user guide back

| The reader sends it back when | So |
|---|---|
| It opens with how the product works inside, and they cannot tell what the guide is for | The lead says what they will be able to do with this guide and who it is for, in the words they use for the task |
| It lists conditions that do not hold for them (the steps for a Mac, in an office that has only Windows), and they stop to work out whether they must act | A condition is there only when some of this guide's readers meet it, next to the step it changes |
| The prerequisites mix what they must have ready with what the installer puts in for them | Prerequisites are only what the reader prepares. What the installer adds is said at the step that runs it |
| The preparation chapter explains how the work itself is done | Each fact sits at the step where the reader needs it: what to type in a field belongs next to the screen that has the field |
| The installation guide repeats the operating manual's daily routine, and the two drift apart | One of them holds it; the other links to it (Related pages, below) |
| A version note or a list of what changed stands between the title and the first step | Changes go to a page of their own. The guide describes the version the reader has |
| It points to a page they were never given | Mention only what this reader has received or can open |
| The text describes what the screenshot already shows, or a numbered mark is never explained | The screenshot or figure carries the step; the text holds what is not in it, and says what each mark is |

## Outline

- `question`: the task in the reader's words ("How do I record a delivery, and what do I do when the count is off?"). `after reading`: what they can do on their own.
- One guide per reader and occasion. The person who installs once and the person who runs it every month open different guides, even when they are the same person.
- Chapters, in the order the reader works. They are usually all `information`:

| Chapter | Holds |
|---|---|
| The whole at a glance | one figure: who does what, in what order, and what comes out. An installation guide with a few steps in a row can go without |
| What to have ready | what the reader prepares, and nothing that happens later |
| One chapter per occasion (a delivery arrives; the stocktake at the end of the year) | the steps, each with the screen it happens on and how to tell that it worked |
| When something goes wrong | what the reader sees, and what to do about it, one row each |
| Related pages | links to the other guides, each with what it is for |
| Appendix | what is looked up, not followed: the list of files, the columns of a report |

- Figures: the whole at a glance, and a screenshot for each step where the reader has to find something on the screen. A step they can do from one sentence (make a folder) needs none.
- Text-only kinds: a guide to a command-line tool, where the commands and their output are the screens. Propose `figures: none (<reason>)`.

## Material

- Do the task yourself on the version the reader has, or get the record of someone who did; note what was on the screen and how long it took. A time is given with what it is the time for ("about 10 minutes for 200 rows").
- Ask who the readers are and where they work before writing conditions: which machines, which network, which rights. A condition nobody meets is left out, not covered to be safe.
- How the product was built, what was tested and why a step was designed this way are material for the team, not for the guide.
- Keep a warning before a step that cannot be undone, how to tell that a step worked, and what to do when it did not. The reader misses these only on the day they need them.

## Body

- Steps that follow each other are a numbered list, one action each, starting with what the reader does. Headings are for occasions and parts, not for single steps.
- Where the reader acts and where they wait can be told apart (Sentences in `elements.md`).
- Marks on a screenshot use the numbers of the steps, and each number is explained once, next to the image or in it (Screenshots and clippings in `elements.md`).
- Names of screens, buttons and files are the ones on the reader's screen.

## Check

After the structural check (step 6), follow the guide from the first step as the reader, using only what it says. Every place where you needed something it does not say is a gap.

When one guide changes, look at the guides next to it: what is now said twice, and what no longer agrees.

## Short documents

A user guide of about two pages or less may carry `size: short` in its outline. It may skip step 7, the argument read by another model; the gate, the structural check, the look at the rendered page and the check skills still run.
