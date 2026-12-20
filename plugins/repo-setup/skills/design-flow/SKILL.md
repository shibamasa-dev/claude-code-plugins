---
name: design-flow
description: Runs the architecture phase of an application repo from 0 to 1. Finds the next design step from codebase-doctor's latest report, calls the part that does it (typed-diagram, /architect, issue-ops, /statechart, dev-flow, a probe subagent) and records each design decision as an issue, not an ADR file. Use when starting the design of a new app, deciding its architecture, or picking the design up where it stopped, or in Japanese 「設計フェーズを始めたい」「アーキテクチャを決めたい」「0→1 で設計して」「設計の続きをやって」「次の設計ステップは？」.
last_reviewed: 2026-12-14
review_after: 2027-06-14
---

# Design flow

Goal: every done criterion in `${CLAUDE_PLUGIN_ROOT}/references/design-criteria.md` holds for this project. This skill only conducts; each part below is the source for how its step is done.

The project is one project root, as codebase-doctor's Step 1 defines it: the repo root, or the folder of one project in a repo that holds several. Every path below is relative to it.

## Gather what exists

Before the first step, and when picking the design up in a new session, look for design material that already exists, so a step never redoes or contradicts it. Run the git commands in the project root (`git -C <project root> ...`), so the paths they list are this project's only:

- Branches not merged into the default branch: `git branch -a --no-merged <default branch>`, then for each `git diff --stat <default branch>...<branch> -- '*.md'`; read the design ones.
- Commits not pushed, on any local branch including the default one: `git log --branches --not --remotes --name-only --oneline -- '*.md'` lists the markdown files they touch; read the design ones.
- Design documents under other names or places (a spec, a design note, a folder per project): search tracked markdown for a `sequenceDiagram`, a components or boundaries table, or words such as architecture and design in the repo's language.
- Decisions already made in issues: the goal issue's body and comments, the bodies of its child issues, and decision tables in comments of related issues.

Show the user what you found and ask which of it is current; feed that into the steps instead of starting from the templates.

## Next step

Read the newest report for this project: in `.context/repo-setup/doctor/` at the repo root, or in `.context/repo-setup/doctor/<project path>/` for a project in a subfolder. Run `repo-setup:codebase-doctor` on the same project root first when there is none, or when the newest one predates the last step you finished. If the report names no design step, the next step is the first one in the criteria file whose criterion does not hold.

## Parts

| Step | Part |
|---|---|
| `purpose` | `workflow:issue-ops` (the architecture goal issue). When the issue has success or acceptance criteria but no representative use case, ask the user for one before writing it |
| `qualities` | No part: Claude asks and proposes in the conversation, as in "The qualities step" below, and writes what the user accepts into the map |
| `flow` | `diagram:typed-diagram` |
| `structure` | `/architect` when installed; otherwise pick the shape where each piece of state has one owner, each task has one way to do it, and callers know least. Write it into the map's two tables: components, with child components where one part of the system has layers of its own (a child's id is its path under its parent's, one level down), and boundaries, one row per component with what it may use. Then make the dependency linter's rules say the same; codebase-doctor's Check 18 lists where they differ, and module-map, when it stops, prints the rows the rules call for |
| `contracts` | `workflow:issue-ops` for the Gherkin criteria; `/statechart` when installed and the flow is stateful |
| `slice` | `workflow:dev-flow` |
| `probe` | A fresh subagent that has not seen this conversation |
| `parallel` | `workflow:issue-ops` |

The `workflow:` and `diagram:` parts come from those plugins of this marketplace; when one is missing, tell the user to install it.

## The qualities step

The user needs targets that match how the app is really used, and for each one a place where Claude reads the result, so nobody measures by hand. A small tool used by a few people may need nothing; that is a complete answer when its use says so, given with the fact of the use that settles it, without going through what does not apply.

- Read the use case in the goal issue, then ask once, and only what is still unclear about the use: how many people or calls, how often, how much data, and what a delay or failure costs.
- Propose only what follows from a fact of that use and would change a design or acceptance decision, each with how it is observed. Prefer what Claude can run itself (a test, a gate step); a production metric says how it is read (a command, a saved query, a CI artifact). Steady measures such as queries per request, payload size or calls per job hold up on shared CI better than wall-clock time, and a heavy measurement says when it runs (each PR, nightly, before release). A threshold with no data behind it may be set after the first measurement.
- Basics that other checks own, such as security, input validation and logging, are not requirements here.
- Write what the user accepts into the map's qualities section, with the fact of the use behind each requirement and where it is observed; the discussion that led to it goes into decision issues like any design decision.
- When codebase-doctor later reports a measurement missing or no longer run, build or wire the measurement; the agreed requirements stay unless the use itself changed.

Two examples of where it can end. A CSV clean-up tool two people run by hand once a week, rerun from the same file when it fails: "nothing beyond the flow working". A public booking API whose opening hour brings bursts, where a slow answer makes people submit twice: no duplicate booking and a bounded number of queries per booking under a burst, observed by a load test in a nightly job, and response time read from the production metrics with a saved query.

## Where things go

- Map and ledger start from `${CLAUDE_PLUGIN_ROOT}/templates/architecture.md` and `${CLAUDE_PLUGIN_ROOT}/templates/capabilities.yaml`. They go where `.claude/architecture.json` names them (codebase-doctor writes it from where they are). A map that already exists stays where it is; to move it, move the file and run codebase-doctor again, so the declaration follows it. With no map yet, they go to `docs/design/architecture.md` (a subfolder, so a layout rule against new files directly under `docs/` is not hit) and `capabilities.yaml` at the project root. In a monorepo of one workspace: one map at the project root, and a ledger (`<pkg>/capabilities.yaml`) only in packages where duplicates tend to appear.
- Decisions: one issue per design decision, a child of the architecture goal issue. Its body is the current decision; a replaced decision stays as a closed child that the new one links to. In a monorepo the title starts with the owning component's id. No ADR files. When a child issue cannot be made (the goal issue is itself a child and the tracker or `workflow:issue-ops` allows no deeper level), the decisions go into a decision table in the goal issue's body (decision / choice / why / status), kept current like a decision issue's body; comments hold only the discussion.
