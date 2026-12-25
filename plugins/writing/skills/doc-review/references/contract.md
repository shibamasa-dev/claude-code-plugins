# Contracts, terms and policies

doc-flow does not write contracts, so this is the one set of rules here that doc-flow's references do not hold. Several rules that make other documents easier to read turn into errors in a contract. The first thing to do with a contract is to decide what not to touch.

The reader is whoever reads it when there is a dispute. The aim is one reading, whoever reads it; smoothness is not the aim.

## What not to flag

| Rule for other documents | In a contract | Why |
|---|---|---|
| Do not repeat a word; vary it | **A defined term is repeated as defined** | Calling "the Services" "the work" later reads as something else |
| Name what is there instead of a number | **References by article and paragraph number are required** | "as set out in Article 4" fixes the scope; restating the content drifts from the article |
| Short sentences | **A condition and its effect stay in one sentence** | Splitting moves what a proviso or a condition applies to |
| One series of option labels | **Enumerations ((1)(2), ①②, (a)(b)) stay** | They are the drafting convention, not option labels |
| Vary sentence length | Not applied | Rhythm is not the aim |
| Use the reader's words | Use the defined term | The definition decides the name |
| A plain word for a rare one; what to do instead of a word like 「適切に」 | Not applied | A legal term or a standard of conduct is chosen for how it is read in a dispute; changing it is legal review's call |

`scan.py` treats a document with three or more article headings (「第 N 条」 or "Article N") as a contract and prints no `label_systems` or `item_xref`. The sentence skill is not run on a contract: its checks for repetition, sentence length and vocabulary clash with the table above. A report never calls a repeated defined term or an article reference hard to read.

## What to look at

Whether a clause is fair or lawful is outside this skill. Look only at whether the document holds together. Where two clauses seem to conflict, say that they seem to; do not say which is right.

- **Defined terms**: each one used in the form it was defined, never before its definition, and no undefined near-synonym beside it.
- **References**: every article, paragraph, item or schedule referred to exists and says what the reference assumes. "The preceding paragraph" points at a paragraph that has such a provision. After articles were added or removed, numbers still line up; no paragraph number repeats.
- **Spelling and variants**: listed together on one line under layout; a variant that may change the meaning ("A or B" against "A and B") gets its own line.
- **What is left to another document**: "as separately agreed", "as set out in the specification". When that document is not at hand, report that this one does not settle the whole.
- **Documents that go together**: the master agreement and the individual contract, the body and its schedules, give the same term, amounts and party names.
- **Version**: is this the signed version or a draft? With two files of similar names, ask which is current.

## Fixing a signed contract

A signed contract cannot be edited. The "how to fix" column gives what can be done instead: a memorandum that corrects it, a change at the next renewal, a confirmed reading recorded with the other party, or a question to the writer.

## Ask the writer

- Is this a draft or the signed version? May it be changed?
- How far may it change: layout only, or the content of the articles too?
- Does it go through legal review separately?
