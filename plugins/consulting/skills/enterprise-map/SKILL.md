---
name: enterprise-map
description: Maps a company or a group of departments - what the business does, which systems run it, how data moves, what is wrong, what it should become - as seven linked tables where every row says its source and how sure it is. Use at the start of a consulting engagement or before a company-wide proposal, when org charts, flow documents, system lists or interview notes must become one picture, to list all functions and find gaps against APQC or SCOR, or to decide which systems to keep, replace, merge or retire and in what order; also when only a part is asked for, such as a client's system or interface list. In Japanese 「業務とシステムを整理して」「業務一覧を作って」「システム一覧と連携を洗い出して」「現状を可視化して」「As-Is と To-Be を整理して」「業務の棚卸しをしたい」「全社の構成を提案したい」「どのシステムを残すか決めたい」. Not for designing one app already decided on (design-flow), drawing one diagram (typed-diagram), writing the proposal document (doc-flow), or mapping a code repository (module-map).
last_reviewed: 2026-12-26
review_after: 2027-06-26
---

# enterprise-map

Turns what a client hands over (organization charts, flow documents, system lists, interview notes) into one set of tables about the whole company, and on to a target state and the order of getting there.

Two things go wrong without a fixed way of working. Facts and guesses get mixed, and a guess that reached a proposal is found by the client in the meeting. And the same system is described in three documents that drift apart, so the next question ("what breaks if we retire this?") means starting over. So every fact lives in one row of one table, rows point at each other by id, and every row says where it came from and how sure it is.

Files of this skill: `references/tables.md` (the seven tables, their columns, examples), `references/frameworks.md` (which framework answers which question, and how to use one without its original), `scripts/gaplog.py` (cases this skill does not cover yet).

## Where files go

| What | Where |
|---|---|
| The tables, one CSV file each, and `overview.md` | `enterprise-map/` in the folder the user works in for this client, or the folder they name. When an earlier map is there, update it instead of starting a second one |
| Agreements for this client (their own category names, a table they added) | `enterprise-map/guide.md`, only when there is something to write |
| The user's own guide, for all of their clients | `~/.claude/consulting/enterprise-map-guide.md`, only what the user promoted there |
| The log of cases this skill does not cover | the plugin's data directory, written only by `gaplog.py`. It holds a kind and a generic name, nothing about a client |

Everything about the client stays in the client's folder. Before the first write inside a git repository, check whether that repository is public, and ask when it is.

Read both guides when they exist. The client's guide wins over the user's, and the user's over this skill.

## The marks every row carries

**Source**: enough to find it again: the file and page or sheet, or who said it and when. "Interview" alone cannot be checked by anyone.

**Certainty**, one of three:

- **confirmed**: a source states it.
- **inferred**: you concluded it. Say from what. A department called "Sales Administration" suggests order entry; the chart does not say so.
- **not known**: nobody has said. For a whole row, something you expect to exist and no source mentions. For one cell, write it in the cell itself, because an empty cell reads as "none".

A row can be confirmed while one cell in it is a guess; mark that cell. What a source confirms also has limits: a standard, a template or a plan says how things should be, and a document from years ago says how they were. Write that in the source cell of each row taken from it ("standard flow, p.3, not the client's own"), because a table gets passed on without the page that explained it. When the user wants today's picture and the source is old, map it as of its date and make "is this still so?" the first question; what you remember about later changes is a hint for a question, not a row. When two sources disagree, keep both values with their dates and make it a question instead of picking one.

A table with many "not known" cells is a good result early on. It is the list of what to ask, and the client can fill it in. A complete-looking table with invented cells costs a second round of interviews.

## The work

Do as much of this as the request needs. A request for an interface list needs systems and hand-overs, not seven tables; say which tables you left out. When the proposal is only named as a later use, stop before the target (7) and offer it. Read `references/tables.md` before the first table: it holds the columns and their names. If it cannot be read, say so in the report, because the tables will then not match earlier ones.

1. **Purpose and scope.** What will be decided with this map, by whom, and which companies, sites and departments are in. This settles the level of detail, so ask when it is not clear and someone can answer. When nobody can, write your assumption at the top of `overview.md` and go on.
2. **All functions on one page.** Everything the company does, in the client's words, from the organization chart and the division of duties. Stay at a level that fits on a page: the point is that nothing is missing. Then hold it against a framework to find what the client forgot to mention (`references/frameworks.md`). A gap goes into the list as a row marked not known, with the check as its source, and becomes a question: the client then corrects one page instead of reading a list that seems to have forgotten personnel. The result of the check goes into `overview.md`: the gaps and what does not apply, in the client's words, not the framework's whole list. Skip the check when the request already names the functions, or when no framework fits the client.
3. **Steps, for the priority functions only.** Choose with the user which functions matter for the purpose, and break only those into steps: who, with what, what comes in, what goes out, what decides the branch. Breaking down everything is where these projects run out of time. Flow charts lose their arrows and lanes when only their text is extracted, so look at the page as an image, large enough to follow each line. Read the legend first: the order of the work and the movement of papers and data are often different line styles, and a hand-over comes from its own line, at the step where that line ends, not from the work moving to another lane.
4. **Systems and hand-overs, linked to the steps.** Every system, and every point where data passes from one to another, including what people carry by hand: a file re-typed from a screen, a printed list, a phone call. Those are often where the trouble is, and system lists leave them out.
5. **Data.** For the things several systems hold (customers, items, orders), which one is the original and which are copies. Sources rarely say so. When they don't, list the systems that hold it and write the original as not known; where one is likely, name it as inferred with the reason, since people correct a proposal more easily than they fill in a blank.
6. **Problems.** Each one points at the rows that show it and says what it costs the business. Keep what the client complained about apart from what you see in the tables (the same data typed twice, two systems doing one job, an interface nobody owns).
7. **Target state and order.** For each system: keep, replace, merge, retire, or build new, with the reason as problem ids, what has to happen first, and the order. Write down at least one other way the whole could be arranged and why it lost; the client will ask. Facts that are still not known and could change the choice go next to it. Whether the target is right is the user's and the client's judgment, so present it as a proposal.

At the end of each step, compare the tables with each other: a step that names a system missing from the systems table, a hand-over whose sender does not exist or that names other people than its step does, a problem with no row behind it. Fix those, or list them as questions.

## overview.md

The one page to read first, in the user's language: the purpose and scope, what was read (with dates, and what kind of document it is), what the tables show in a few sentences, the result of the gap check when one was made, the open questions in the order they matter with who could answer each, and what was not done.

## Handing over

| Next | Goes to | When it is not installed, say (in the user's language) |
|---|---|---|
| A diagram of flows, systems or the target | `diagram:typed-diagram` (flow, swimlane, component) or `diagram:one-page-diagram` (one picture of the whole), from the plugin `diagram`. Draw from the tables, with their names | diagrams not drawn: the `diagram` plugin is not installed |
| The proposal or report itself | `writing:doc-flow`, and `writing:doc-review` before it goes out, from the plugin `writing`. The tables are its material | proposal document not written, or not reviewed: the `writing` plugin is not installed |
| A system the target says to build | `repo-setup:design-flow`, from the plugin `repo-setup`, in that system's own repository | design of the new system not started: the `repo-setup` plugin is not installed |

All three plugins are in this marketplace (`shibamasa-dev/claude-code-plugins`). Offer the next one when the tables are ready; do not start it unasked. The "not done" lines are for what the user asked for or named as the next use of the map. When the user asked for one that is missing, give the install command, `/plugin install <name>@shibamasa-plugins`, and deliver the tables anyway.

## Report

Tell the user, briefly: which tables were made, how many rows are confirmed, inferred and not known, and which columns are mostly not known or guessed even in confirmed rows; the questions that matter most; what was written from memory of a framework instead of its original; and what was not done or not checked.

## Cases this skill does not cover yet

When the work met something the references do not cover (an industry with its own process framework, a kind of table the client needed, a kind of source that needed its own way of reading), log it once:

```bash
CLAUDE_PLUGIN_DATA='${CLAUDE_PLUGIN_DATA}' python3 "${CLAUDE_PLUGIN_ROOT}/skills/enterprise-map/scripts/gaplog.py" add --kind <framework|table|source|other> --name <generic-name>
```

The name is a general term such as `hospital-processes` or `batch-schedule`. Never a client, system, department or project name: the log outlives the engagement. When no general term fits, do not log it.

After the report, or when the user asks to go through the log, run the same command with `list`. Usually there is nothing to tell the user: a first, ordinary case stays in the log without a word. A line that starts with `candidate` has come up several times, and one serious case can be enough on its own; several from one client may only be that client's way. For a case worth adding, tell the user what you would write and offer the scope:

- this client: `enterprise-map/guide.md`
- all of the user's clients: `~/.claude/consulting/enterprise-map-guide.md`
- every user of this plugin: a PR to its references. Read the diff for anything that identifies a client, a detail of the case as much as a name.

Write it only on the user's yes, then mark it with `done --kind <kind> --name <name> --to <project|user|public>`. Do not bring this up at the start of new work.
