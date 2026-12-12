# Good and bad examples

Short, general examples per shape, written for this file. Read them in step 1 next to `argument-shapes.md`. They are models to write from, not test answers. Real before/after pairs of a project stay in that project's repo, listed under `## Examples` in its `writing-guide.md`; read those first when they exist, because they show this reader's own taste.

## consult

Question: a 40-person company asks whether it should adopt a password manager.

Bad outline:

1. Recommendation: adopt product X company-wide | judgment | X is the best fit
2. Market overview | context | there are many products
3. Product comparison (12 rows) | analysis | X scores highest
4. Weaknesses of each product | analysis | every product has at least 3 weaknesses

Why it is bad: the conclusion was fixed before any material was read, so chapters 2 to 4 can only defend it; chapter 2 does not move the answer; chapter 4 lists weaknesses to fill a quota, including ones that only hold at a 5,000-person scale.

Good outline (provisional conclusion: adopt one with shared vaults, starting with the finance team; would change if: companies of this size that adopted one still leak through sharing):

1. Your question and your situation | context | 40 people, shared spreadsheets of passwords, no IT staff
2. What the incidents in companies of your size show | analysis | most leaks start from reused and shared passwords (figure: causes by company size; clipping: the source's table)
3. What a password manager changes at your size | analysis | shared vaults replace the spreadsheet; the admin work is about an hour a month
4. Recommendation | judgment | adopt one with shared vaults; start with the finance team; revisit if you hire IT staff

## compare

Bad: three options described one after another, each in its own chapter, with the recommendation in the last line. The reader has to build the comparison in their head.

Good: the recommendation and its deciding reason in the lead; one table that scores every option on the reader's three criteria; one chapter per criterion that changes the outcome; one paragraph on why each other option lost.

## problem-target

Bad: the target state is described as a list of features ("single sign-on, audit log, mobile app") with no picture of the current state, so the reader cannot see what moves.

Good: a figure of how expense reports flow today (paper, four hand-offs, two weeks); the target in one sentence with a figure of the same flow afterwards; the steps between them in order.

## inform

Bad: a briefing on a new law that ends with "Decisions we need from you: 1. Which option do you prefer? 2. When can you reply?". The reader asked to be informed, so the questions read as work pushed onto them.

Good: the same briefing ends with conditions: "If you keep customer data only in Japan, the new rules do not change your contracts. If you use an overseas cloud service, clause 5 of your contract needs ...". The reader finds their own case without replying.

## argue

Bad: an essay that opens with three paragraphs on how fast AI tools change, states its claim ("review the prompt, not only the code") in the last paragraph, and has no chapter on why a reader might disagree.

Good: the problem in two paragraphs (a team that reviews every diff an agent writes and still ships the same bug twice); the claim as its own chapter; one chapter on the mechanism (the bug came back because the instruction that produced it was never changed); one chapter on the objection that prompts are not reviewable artifacts, conceding where it holds; one chapter on what a reviewer does differently on Monday.

## Counter-evidence

Bad: "Include at least 3 weaknesses" answered with three weaknesses, one of which (vendor support in 40 languages) does not matter to a team that works in one.

Good: the two weaknesses that change the decision under the reader's conditions, and one line in the report saying a third was looked for, which ones were checked, and why they do not apply to a team of this size.
