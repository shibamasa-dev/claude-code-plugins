---
name: design-flow
description: Runs the architecture phase of an application repo from 0 to 1. Finds the next design step from codebase-doctor's latest report, calls the part that does it (typed-diagram, /architect, issue-ops, /statechart, dev-flow, a probe subagent) and records each design decision as an issue, not an ADR file. Use when starting the design of a new app, deciding its architecture, or picking the design up where it stopped, or in Japanese 「設計フェーズを始めたい」「アーキテクチャを決めたい」「0→1 で設計して」「設計の続きをやって」「次の設計ステップは？」.
last_reviewed: 2026-12-08
review_after: 2027-06-08
---

# Design flow

Goal: every done criterion in `${CLAUDE_PLUGIN_ROOT}/references/design-criteria.md` holds for this repo. This skill only conducts; each part below is the source for how its step is done.

## Next step

Read the newest report under `.context/repo-setup/doctor/`. Run `repo-setup:codebase-doctor` first when there is none, or when the newest one predates the last step you finished. If the report names no design step, the next step is the first one in the criteria file whose criterion does not hold.

## Parts

| Step | Part |
|---|---|
| `purpose` | `workflow:issue-ops` (the architecture goal issue) |
| `flow` | `diagram:typed-diagram` |
| `structure` | `/architect` when installed; otherwise pick the shape where each piece of state has one owner, each task has one way to do it, and callers know least |
| `contracts` | `workflow:issue-ops` for the Gherkin criteria; `/statechart` when installed and the flow is stateful |
| `slice` | `workflow:dev-flow` |
| `probe` | A fresh subagent that has not seen this conversation |
| `parallel` | `workflow:issue-ops` |

The `workflow:` and `diagram:` parts come from those plugins of this marketplace; when one is missing, tell the user to install it.

## Where things go

- Map and ledger start from `${CLAUDE_PLUGIN_ROOT}/templates/architecture.md` and `${CLAUDE_PLUGIN_ROOT}/templates/capabilities.yaml`. They go where `.claude/architecture.json` names them (codebase-doctor writes it from where they are), else to `docs/architecture.md` and `capabilities.yaml` at the root. In a monorepo: one map at the root, and a ledger (`<pkg>/capabilities.yaml`) only in packages where duplicates tend to appear.
- Decisions: one issue per design decision, a child of the architecture goal issue. Its body is the current decision; a replaced decision stays as a closed child that the new one links to. In a monorepo the title starts with the owning component's id. No ADR files.
