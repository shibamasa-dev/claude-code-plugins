# consulting

English | [日本語](README.ja.md)

Skills for consulting engagements: getting from a client's scattered documents to one picture of the company.

## Install

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install consulting@shibamasa-plugins
```

## Skills

| Skill | Use it for |
|---|---|
| `enterprise-map` | Mapping what a company does, which systems run it, how data moves between them, what is wrong, and what it should become. Works from organization charts, flow documents, system lists and interview notes, for a whole company or a few departments |

### What `enterprise-map` makes

Seven tables, one item per row, joined by ids. A small request gets only the tables it needs.

| Table | Holds |
|---|---|
| Functions | everything the company does, on about one page, in the client's words |
| Steps | the priority functions step by step: who, with what, what goes in and out |
| Systems | every system, spreadsheets that a function depends on included |
| Hand-overs | what passes from where to where, how, and what starts it, including what people type again or carry on paper |
| Data | which system holds the original and which hold copies |
| Problems | what goes wrong, with the rows that show it |
| Target and migration | keep, replace, merge, retire or build new, with the reason and the order |

Every row says where it came from and whether it is confirmed, inferred or not known. What nobody has said is written as not known, and becomes the list of questions for the client. `overview.md` is the page to read first: the scope, what was read, the open questions and what was not done.

The order of work, from the list of functions to the order of migration, is in the skill. Whether the target is the right one stays your and the client's judgment.

### Frameworks

APQC's process framework and SCOR are used to find functions nobody mentioned, not as the structure of the client's company. The original is used when you have a copy, or a public page allows it. Otherwise Claude works from what it knows and marks the row "from memory, original not checked". The plugin ships no classification table.

### With other plugins

Diagrams are drawn by [diagram](../diagram/README.md), the proposal document is written and reviewed by [writing](../writing/README.md), and a system you decide to build is designed with `design-flow` of [repo-setup](../repo-setup/README.md). Without them the tables are still made, and the report says what was not drawn, written or reviewed.

## Configuration

The plugin has no settings and no hooks.

### Where files go

| What | Where |
|---|---|
| The tables (`*.csv`), `overview.md` and, when there is one, the client's `guide.md` | `enterprise-map/` in the folder you work in, or the folder you name |
| Your own guide for all clients, once you promote something to it | `~/.claude/consulting/enterprise-map-guide.md`. Uninstalling leaves it |
| The log of cases the skill does not cover yet | `enterprise-map/gaps.jsonl` in the plugin's data directory, or `~/.claude/state/consulting/enterprise-map/` when that is not set. It holds a date, a kind and a general name. Uninstalling the plugin from the last place it is installed deletes the data directory, unless you pass `--keep-data` |

Nothing about a client is written outside the client's folder.

## Limitations

- The tables are as good as the documents. A department name does not say what the department does, and a flow document may describe how things should be; the skill marks both, and the client has to confirm them
- What comes from memory of a framework can be out of date, its numbers above all
- The script checks the form of a name in the log, not that it is a general term

## Requirements

- Python 3.9 or later, for the log of uncovered cases and the tests
- For PDFs whose flow charts must be read as images: a client that shows PDF pages to Claude, or poppler (`pdftoppm`)

## Tests

```bash
bash plugins/consulting/tests/run-all.sh   # the log script
```
