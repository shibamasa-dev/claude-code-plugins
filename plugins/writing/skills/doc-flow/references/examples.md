# Good and bad examples

Short, general examples per shape, written for this file. Read them in step 1 next to `argument-shapes.md`. They are models to write from, not test answers. Real before/after pairs of a project stay in that project's repo, listed under `## Examples` in its `writing-playbook.md`; read those first when they exist, because they show this reader's own taste.

## consult

Question: a 40-person company asks whether it should adopt a password manager.

Bad outline:

1. Recommendation: adopt product X company-wide | X is the best fit
2. Market overview | there are many products
3. Product comparison (12 rows) | X scores highest
4. Weaknesses of each product | every product has at least 3 weaknesses

Why it is bad: the answer comes before the reader has seen their own situation, chapter 2 does not move the answer, and chapter 4 lists weaknesses to fill a quota, including ones that only matter at a 5,000-person scale.

Good outline:

1. Your question and your situation | 40 people, shared spreadsheets of passwords, no IT staff
2. What the incidents in companies of your size show | most leaks start from reused and shared passwords (figure: causes by company size, clipping from the source)
3. What a password manager changes at your size | shared vaults replace the spreadsheet; the admin work is about an hour a month
4. Recommendation | adopt one with shared vaults; start with the finance team; revisit if you hire IT staff

## compare

Bad: three options described one after another, each in its own chapter, with the recommendation in the last line. The reader has to build the comparison in their head.

Good: the recommendation and its deciding reason in the lead; one table that scores every option on the reader's three criteria; one chapter per criterion that changes the outcome; one paragraph on why each other option lost.

## problem-target

Bad: the target state is described as a list of features ("single sign-on, audit log, mobile app") with no picture of the current state, so the reader cannot see what moves.

Good: a figure of how expense reports flow today (paper, four hand-offs, two weeks); the target in one sentence with a figure of the same flow afterwards; the steps between them in order.

## inform

Bad: a briefing on a new law that ends with "Decisions we need from you: 1. Which option do you prefer? 2. When can you reply?". The reader asked to be informed, so the questions read as work pushed onto them.

Good: the same briefing ends with conditions: "If you keep customer data only in Japan, the new rules do not change your contracts. If you use an overseas cloud service, clause 5 of your contract needs ...". The reader finds their own case without replying.

## Counter-evidence

Bad: "Include at least 3 weaknesses" answered with three weaknesses, one of which (vendor support in 40 languages) does not matter to a team that works in one.

Good: the two weaknesses that change the decision at the reader's scale, and one line saying the others were checked and do not apply at this size.
