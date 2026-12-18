# testing

English | [日本語](README.ja.md)

Skills and hooks for designing and running tests.

## Install

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install testing@shibamasa-plugins
```

## Skills

| Skill | Use it for |
|---|---|
| `testcase-generator` | Writing Gherkin test cases from specs, code or PRs |
| `rule-test-check` | Checking, rule by rule, whether the tests notice when the design is broken: it breaks each rule in a temp copy and reports caught / partly / missed / no test and the other verdicts, with the missing test per gap. A rule whose decision is caught while an entry point to it is loaded by no test is counted apart |

- **rule-test-check** never edits the repository. Breakages run in a copy under the system temp directory, one at a time (a lock serializes matchers that run in parallel), and `rtc.py finish` compares the repository's checksums with those taken at the start. The test command must pass twice before anything is broken; exclude a flaky test in the command. Commands run from the copy's root, so they take paths relative to the repository (one that names the repository's own path is refused). Install the repository's dependencies first: `start` stops before running anything when `package.json` declares dependencies with no `node_modules` (Yarn Plug'n'Play aside), or `uv.lock` has no `.venv` (or no folder at `UV_PROJECT_ENVIRONMENT` when that is set), and names the command. A failing test counts as a catch only when it exercises the broken rule, not when it failed because of test order. The report shows working time apart from elapsed time, lists the extractor's doubts for you to decide, and tells files changed by commits made during the run (a `git pull`) apart from edits. A full run on a large design costs hundreds of thousands of tokens; `start` prints an estimate, and a scope (one module, only must rules) cuts it

## Hooks

| Hook | When | What it does |
|---|---|---|
| testcase-lint | After Edit or Write | Checks that test-case artifacts follow the style guide |
| full-test-gate | Session start, before Bash | Reports how much has changed since the last full test run, and blocks release-like commands while unverified changes exist |
| rule-extractor-guard | Before Read, Write, Edit, MultiEdit, NotebookEdit, Glob, Grep, Bash, WebFetch, WebSearch | Lets the `rule-extractor` agent of `rule-test-check` read only the run's numbered design document and write only its `rules.json`; every other agent and the main session pass through |

- **full-test-gate** runs only in projects whose default branch has `.claude/full-test.json`. The file is read from `origin/<default>`, not the working tree, so a branch cannot change the command or the gate it is judged by: a new or changed config takes effect once it is merged to the default branch and your local `origin/<default>` is fetched (a repo without an `origin` remote reads the working tree). The format is described at the top of [`hooks/full-test-gate.py`](hooks/full-test-gate.py). `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/full-test-gate.py" run` runs the full test suite and records it if it passes; `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/full-test-gate.py" run --working-tree` runs the working tree's config to try it before merging and never records; `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/full-test-gate.py" status` shows the changes since the last run. The hook messages print the `run` command with the full path and a `CLAUDE_PLUGIN_DATA=...` prefix: copy it from there, and put the same prefix in front of `status` and `run --working-tree`. Bash does not get that variable, so a command without the prefix reads and records in a different directory than the hook, and says so on stderr

## Agents

| Agent | What it does |
|---|---|
| `rule-extractor` | Writes the rules of a design document for `rule-test-check`. Sees the design only (tools: Read and Write, narrowed further by rule-extractor-guard), so rules don't repeat what the code does |
| `rule-matcher` | Finds the code and tests behind each rule, breaks it through the skill's `rtc.py` in a temp copy, and records a verdict |

Both are dispatched by `rule-test-check`.

## Configuration

### Where files go

| What | Where | Uninstalling the plugin removes it |
|---|---|---|
| full-test-gate records (the last full run per project) | `${CLAUDE_PLUGIN_DATA}/full-test/` (`~/.claude/plugins/data/<plugin id>/`) | Yes, from the last scope it is installed in, unless you pass `--keep-data` |
| The same records with `FULL_TEST_STATE_DIR` set, or written by a run without `CLAUDE_PLUGIN_DATA` | that directory, or `~/.claude/state/testing/full-test/` | No |
| full-test-gate's marker for a failed `origin` lookup | `<git common dir>/full-test-gate-origin-miss` | No |
| full-test-gate's record of origin's last answer (the default branch and its commit then) | `<git common dir>/full-test-gate-origin-head` | No |
| `rule-test-check` runs (rules, breakage log, verdicts, report) | `<repo>/.context/testing/rule-test-check/<run-id>/`, excluded from git through `.git/info/exclude`; the temp copy goes to the system temp directory and is removed by `finish` | No |
| The project's own test knowledge that `testcase-generator` reads (perspectives, UI terms, playbook, test policy) | `.claude/knowledge/` in the project | No |
| Test cases from `testcase-generator` | next to the repo's existing test-case files, else `docs/testcases/<topic>.md`; the session scratchpad when you only want to read them | No |

```bash
claude plugin uninstall testing@shibamasa-plugins --keep-data
```

Coming from an older version, the first run copies `~/.claude/state/full-test/` to the new place once and leaves the old directory as a backup. Bash does not get `CLAUDE_PLUGIN_DATA`, so the `run` command the hook prints starts with `CLAUDE_PLUGIN_DATA=...`; keep that prefix, or the run is recorded where the hook does not look.

## Limitations

The checks that read their config from the default branch (full-test-gate) defend against what a branch's content can change (committed files, pushed branches). They trust the local git configuration and environment, and origin's default branch is the authority: in a fork workflow that is the fork, not `upstream`. When origin's default branch cannot be determined (no usable local `origin/HEAD` and origin unreachable), the check does not run, says so, and asks origin again no sooner than an hour later. The local `origin/HEAD` is used without a network call while origin has confirmed it and the branch it names has not moved since; once a fetch moves that branch (for example a branch pushed under the old default's name after a rename), the next call asks origin once. If origin cannot be reached then, or the same check's network attempt failed within the past hour, the local answer is kept, so until origin answers a branch pushed under the old default's name can still supply the config. An `origin/<old default>` that never moves (deleted on origin after a rename but not pruned) is not re-asked about and keeps supplying the config as it was at the rename until it moves or `git fetch --prune` removes it. In a partial clone, a config file whose content is not local is fetched with a 5-second limit; after a failure the check reports it as unreadable and fetches again no sooner than an hour later. A project `.claude/settings.json` can disable a plugin (`enabledPlugins`) and set environment variables for the session (`env`), so a PR that changes that file needs a human look at the diff; only managed settings can prevent it.

## Requirements

macOS or Linux, `python3`, `git`. `rule-test-check` also needs the toolchain the repository's own test command uses

## Tests

```bash
bash plugins/testing/tests/run-all.sh
```
