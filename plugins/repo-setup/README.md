# repo-setup

English | [日本語](README.ja.md)

Skills for bootstrapping a repo.

## Install

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install repo-setup@shibamasa-plugins
```

## Skills

| Skill | Use it for |
|---|---|
| `codebase-doctor` | Checks whether a repo has the basics in place (tests, CI, lint, initial security settings, …). In an empty repo it asks the purpose, proposes a stack and records it in CLAUDE.md. In an app repo's design phase it checks the [design criteria](references/design-criteria.md), writes `.claude/architecture.json` (where the map, ledgers and check script are), copies a check script for CI and proposes the stack's dependency linter. Its report also shows which [verification layers](skills/codebase-doctor/references/verification-layers.md) the phase needs are covered or missing, with a technique for the detected stack for each missing one. In a repo that holds several independent projects it audits one project folder at a time, with that folder's own phase |
| `design-flow` | Runs the architecture phase of an app repo from 0 to 1: finds the next design step from the codebase-doctor report and uses the part for that step (a skill, or a fresh subagent for the probe step); it first gathers design material that already exists (unmerged or unpushed branches, documents under other names, decisions in issues); each design decision is an issue, not an ADR file (a decision table in the goal issue when the goal is itself a child issue). The done criteria are in [`references/design-criteria.md`](references/design-criteria.md) |
| `remote-setup` | Creates a setup scaffold for cloud environments such as claude.ai/code and Cowork |
| `verification-skill-builder` | Writes a project's own `verify-<app>` skill that drives the real app in script order in an isolated run, keeps observed evidence, and maps each feature as action → command → result |
| `python-venv` | Decides where a venv goes (the repo's `.venv`, or a shared venv per purpose when another repo or a worktree uses it), adds packages to a shared venv without breaking it, and cleans up dead venvs: a read-only inventory, `uv pip freeze`, then delete |

The test-design check in `codebase-doctor` (Check 6b) reads where test artifacts belong from the `testcase-generator` skill in [testing](../testing/README.md). Without the testing plugin, that check is SKIPPED (excluded from the score).

## Configuration

`userConfig` keys, set when you enable the plugin or later with `/plugin`:

| Key | Default | Meaning |
|---|---|---|
| `shared_venv_dir` | `~/.venvs` | Folder for venvs that more than one repo or worktree uses, one per purpose. python-venv puts shared venvs here and its inventory scans it. Empty means `~/.venvs` |

### Where files go

| What | Where |
|---|---|
| codebase-doctor reports | `.context/repo-setup/doctor/` in the repo (`.context/repo-setup/doctor/<project path>/` when the audit is of one project in a repo that holds several); the skill adds `.context/` to `.git/info/exclude` first, so they stay out of git |
| What the skills set up for you to commit | in the repo: the Decided setup section of `CLAUDE.md`, the architecture map `docs/design/architecture.md` and capability ledger `capabilities.yaml` (in a monorepo, `<pkg>/capabilities.yaml` in the packages that need one) (design-flow; in the project's folder when the repo holds several projects; elsewhere when `.claude/architecture.json` says so), `.claude/skills/verify-<app>/`, `scripts/remote-setup/` |
| What codebase-doctor writes or copies for an app's design | `.claude/architecture.json` (generated; don't edit it), and on approval a copy of [`templates/check-architecture.py`](templates/check-architecture.py) for CI (for GitHub Actions, `.github/scripts/check-architecture.py`; for one project in a repo of several, `<project>/scripts/architecture/check-architecture.py`, and `.claude/architecture.json` in the project's folder) |
| The log of the generated setup script | `~/.cache/remote-setup/<repo>.log` on the machine that runs it |

python-venv writes nothing itself: its inventory script only reads. The frozen `requirements-frozen-<venv name>-<date>.txt` it asks for goes next to the venv being deleted.

It keeps nothing in its plugin data directory, so uninstalling removes none of these files.

## Requirements

macOS or Linux, `python3`, `git`, `gh`; `uv` for python-venv's install and freeze steps (the inventory needs only `python3`); the `workflow` and `diagram` plugins from this marketplace for design-flow's steps, and `/architect` and `/statechart` where installed

## Tests

```bash
bash plugins/repo-setup/tests/run-all.sh
```
