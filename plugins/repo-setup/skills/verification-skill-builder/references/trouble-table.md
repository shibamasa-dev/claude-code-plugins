# Trouble table

One table per project: the troubles it expects, how each is noticed, which log narrows the cause, and the date each was last caused on purpose and the log was seen to point to the cause. This file is the single source for where the table lives and what it starts as; `codebase-doctor` (Check 17b) reads it here.

## Where it lives

`docs/operations/troubles.md` in the project root (the repo root, or the project folder in a repo that holds several projects). It is a project document, not part of the verification skill, so it stays when no verification skill is built.

## Template

Copy this as it is. It has no rows on purpose: see "The trouble table" in SKILL.md.

```markdown
# Troubles

The troubles this project expects. Add a row when a trouble is expected or has happened; the verification skill causes each one and fills the last column when the log pointed to the cause.

| Expected trouble | How it is noticed | Which log narrows the cause | Last caused and confirmed |
|---|---|---|---|
```

Translate the headings once into the language the project's docs use if that is not English, and keep the four columns in this order.
