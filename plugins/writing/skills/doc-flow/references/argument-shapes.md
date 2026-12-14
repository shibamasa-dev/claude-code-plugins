# Argument shapes

Pick one primary shape in step 1 and build the outline from it. The shape gives a default order of chapters and a usual place for the conclusion; chapters of another shape may sit inside it (a `consult` report may hold a `compare` chapter). Pick by what the reader asked for and what they do after reading, not by how much material there is, and not by the layout a draft already has: a reply to a consultation is `consult` even when it lays out options the writer brought in; it is `compare` only when the reader named the options. A reader's block in the guide can override a shape's defaults.

| Shape (`shape:`) | Use when the reader | Where the conclusion usually sits |
|---|---|---|
| `consult` | asked a question and wants an answer they can follow | the last chapter |
| `compare` | has to choose between named options | chapter 1, or the lead |
| `problem-target` | has a problem and needs to see where to move | the chapter that names the target |
| `argue` | asked nothing, and is to be persuaded of a claim they may doubt (an essay, an opinion piece) | the chapter that states the claim, early |
| `inform` | asked to be kept informed; no reply is expected | none |

When none fits as the primary shape, say so to the user at the gate.

## Chapter roles

Every chapter in the outline has one role. Analysis and judgment chapters carry the argument, so each needs a claim that could turn out wrong ("Most leaks at this size start from shared passwords", not "Leak causes").

| Role | The chapter |
|---|---|
| `context` | sets out the question, the situation or the scope |
| `analysis` | states what the material shows |
| `judgment` | recommends, chooses or sets a target |
| `information` | gives facts the reader needs, with no judgment (most chapters of `inform`) |
| `appendix` | holds method, full data or long lists that support the report without carrying the argument |

## Readers with no standard of their own

Some readers have no internal standard to answer from: a client not versed in IT asked "what is your security standard?", or a team with no policy for the topic asked how to set one up. Asking them to choose ("which level do you want?") hands back the question they brought, and the document reads as work pushed onto them.

- Do not ask them to choose. Lay out the common options, recommend one with the reason, and say what you need from them to go ahead.
- For a prototype or a demo, build it on the recommendation and show it, instead of sending a list of questions first. The reader reacts to something they can see.
- Ask the reader only for facts of how they work today (how many people, which tools, who approves what). Those they can answer; a standard they do not have, they cannot.
- In `inform`, nothing is asked: the facts you would ask for become conditions ("if approvals go through one manager, then ...").

Record that the reader has no such standard on the outline's `reader:` line, and under the reader's block in the guide once it is confirmed.

## consult: answer a consultation

Chapters, in order:

1. The question and the current situation: the reader's own words for what they asked, and the facts of their situation that the answer depends on (scale, constraints, what is already in place).
2. What the material shows: one chapter per finding that bears on the answer. Each finding is stated as a claim, with the figure or clipping that shows it. Counter-evidence sits in the chapter it qualifies, kept when its conditions hold for the reader's.
3. Recommendation: what to do, for this reader, and the conditions under which the recommendation would change.

By default the recommendation is not put at the top: a reader who asked a question reads the situation and the evidence first, and a recommendation in the lead can read as a verdict reached before looking. A reader who wants the answer first (their block in the guide says so) gets it in the lead. Either way, every chapter before the recommendation must make it more likely; a chapter that does not is cut or moved to an appendix.

What the answer depends on in the reader's situation, and the material does not settle, is written as conditions with what follows from each case ("if approvals go through one manager, then ..."), not as a chapter of questions back to the reader. A fact only the reader can give, without which the recommendation cannot go ahead, is asked once, where requests go, with what changes depending on the answer.

## compare: compare options and recommend

1. The recommendation and the one reason that decides it (in the lead or chapter 1).
2. The options and the criteria, chosen from what the reader cares about, before any option is scored.
3. The comparison: one table or figure that scores every option on every criterion, then a chapter per criterion that changes the outcome.
4. Why the other options lost, in the reader's terms.
5. What it takes to start.

Weaknesses of an option are listed when they change the outcome under the reader's conditions. A row of weaknesses added for balance, or to reach a number, reads as forced.

## problem-target: from the current problem to a target

1. The problem, with the evidence that it is a problem for this reader (a figure of the current state works better than prose).
2. The target state, concrete enough that the reader can tell when they are there. The conclusion is stated here.
3. The path: the steps from now to the target, in order, each with what it needs.
4. What happens if nothing changes.

## argue: state a claim and defend it

For a reader who did not ask a question and is not choosing between options: the writer has a claim and the reader may doubt it.

1. The problem: the reader's situation that makes the claim matter, in a few paragraphs.
2. The claim, stated so it could be wrong. The conclusion is stated here.
3. How it works, or why: the mechanism or the evidence, one chapter per line of support.
4. Trade-offs and objections: the strongest objection, answered or conceded, and where the claim does not hold.
5. What it changes for the reader in practice.

Unlike `consult`, the claim comes early: the reader did not ask, so they read on only once they know what is claimed. Unlike `problem-target`, there is no target state to reach, only a claim to accept or reject. An objection chapter that answers only weak objections reads as a straw man; take the one a doubting reader would raise.

## inform: provide information

1. What this document covers and what it does not.
2. One chapter per topic, each opening with the fact the reader needs.
3. Assumptions, written as conditions: "if your team keeps files on a shared drive, then ...". Not as questions to the reader.

No reply is asked of the reader. There is no "decisions we need from you" section and no list of questions; when something depends on the reader's situation, write the condition and what follows from each case. The outline needs no `conclusion` or `would change if`, and the argument read reports what the reader now knows instead of a conclusion.
