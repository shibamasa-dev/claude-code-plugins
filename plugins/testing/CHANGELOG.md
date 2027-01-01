# Changelog

Change history of the testing plugin. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are the `version` in plugin.json.

## [0.8.2] - 2027-01-02

### Fixed
- rule-test-check: the skill and the `rule-matcher` agent put the path of `rtc.py` in quotes, so the commands run when the plugin's path has a space or a `$` in it, as it can when the Claude desktop app loads the plugin (#279).

## [0.8.1] - 2026-12-22

### Changed
- testcase-generator: the template for project-specific perspectives names the common file by plugin and skill instead of a `${CLAUDE_PLUGIN_ROOT}` path, so no path of one user's machine ends up in the project.

## [0.8.0] - 2026-12-18

### Changed
- rule-test-check: a verdict `caught` may carry `entry_untested`, naming an entry point (a route, a command) that no test loads while the decision behind it is caught. The summary counts these in their own column, `caught, entry untested`, and `caught` counts only the rest; `verdicts.tsv` shows the same label (#241).
- rule-test-check: a failing breakage counts as a catch only when the failing test exercises the broken behavior. A verdict lists failures caused by something else (test order, a shared fixture) in `unrelated_failures` with a reason; `finish` counts those breakages as green, refuses a discount that names no failing breakage of the rule or a label several failing breakages carry (each breakage gets a number `n` to name it by), takes `static` only from a breakage the tests did not catch, and lists the discounted failures in the report. `rtc.py break` now runs the probe on failing breakages as well, so such a breakage can back `missed` (#241).
- rule-test-check: the report shows working time (from `start` to the last file the agents wrote, with copy and baseline, extraction and matching apart) next to the elapsed time, so a wait before `finish` no longer reads as work. `finish` prints both in seconds and minutes (#241).
- rule-test-check: SKILL.md says the token figures come from each subagent's completion notice, since a subagent can't see its own use (#241).
- rule-test-check: `start` records the commit checked out before it reads the design and takes its checksums, and stops (removing the copy) when a commit lands while it copies. When the checkout moves later in the run (a `git pull` by another process), `finish` lists the files those commits changed and that match the new HEAD apart from edits, names the commits and the commit the verdicts describe, and fails only on edits (#241).
- rule-test-check: `start` stops before copying or running anything when `package.json` declares dependencies or workspaces and there is no `node_modules` (and no Yarn Plug'n'Play), or `uv.lock` has no `.venv` (or no folder at `UV_PROJECT_ENVIRONMENT`), and prints the install command to run in the repository (#241).
- rule-test-check: the extractor writes what it is unsure of (`doubts` in `rules.json`: a `breaks_if` that looks inverted, a severity that looks too low); matchers read them, and the report lists them for the user to decide (#241).

## [0.7.1] - 2026-12-17

### Added
- testcase-generator: `test-policy.md` in the project-specific layer (`.claude/knowledge/`), the project's test policy drafted from its design document: what each layer of tests covers, the things that must never happen, and that tests are written from those rules. Unlike the other files of that layer it is drafted, not left empty; only what the design does not say stays empty, and the user is told which sections are which. codebase-doctor (repo-setup) reads its location here (#229).

## [0.7.0] - 2026-12-17

### Added
- `rule-test-check` skill: checks, rule by rule, whether the tests notice when a rule from the design document is broken. A design-only extractor writes the rules (must / should / minor, quote, line, ambiguities); matchers break each rule in a temp copy one at a time through `scripts/rtc.py`, confirm with a probe that a green breakage really changed behavior, and record a verdict (caught, partly, missed, no test, static, by review, outside, code differs, rule wrong). `rtc.py finish` refuses verdicts the recorded breakages don't back, compares the repository's checksums with those taken at the start, and writes `report.md` and `verdicts.tsv` under `.context/testing/rule-test-check/<run-id>/` (#228). The copy carries the dependency directories and the repository's own links, with paths into the repository (links, editable installs, an activated venv's variables) pointed at the copy; commands that name the repository's own path are refused; a killed run's test process is stopped by the next command; timeouts are never taken as evidence.
- `rule-extractor` and `rule-matcher` agents, dispatched by `rule-test-check`.
- `rule-extractor-guard` hook: the `rule-extractor` agent may read only the run's numbered design document and write only its `rules.json`; other agents and the main session pass through.

## [0.6.1] - 2026-11-26

### Fixed
- full-test-gate reads the local `origin/HEAD` without a network call only while origin has confirmed it and the branch it names has not moved since (`<git common dir>/full-test-gate-origin-head` holds the name and commit). After a fetch moves that branch, for example a branch pushed under the old default's name once the default was renamed and the old branch deleted on origin, the next call asks origin once, so the pushed branch no longer supplies the config. When origin cannot be reached then, the local answer is kept. The first call after this update asks origin once per clone, and so does the first call after each fetch that moves the default branch (one `ls-remote`, about half a second against GitHub); a locally set `origin/HEAD` is reset to origin's answer whenever origin is asked; within an hour of a failed network attempt by the same check origin is not asked and the local answer is kept. The stamp records the branch as it was before origin was asked, so a fetch that moves it meanwhile makes the next call ask again; a failed blob probe (git before 2.46 rejects a missing tip) counts as not local (#86).
- full-test-gate: a fetched tag or branch named `origin/<default>` no longer hides a valid `origin/HEAD`: `symbolic-ref` is read in full and `refs/remotes/origin/` stripped, instead of `--short`, which printed `remotes/origin/<default>` and made every call ask origin (#86).
- full-test-gate compares, records and measures against `refs/remotes/origin/<default>` (or `refs/remotes/<base>`) when that ref exists, so a tag named `origin/main` (git looks up tags before remote-tracking refs) no longer stands in for the comparison base (#86).
- full-test-gate: in a partial clone (`--filter=blob:none`) whose `.claude/full-test.json` blob is not local, the blob is fetched with a 5-second limit and a failure is cached for an hour like a failed default-branch lookup, so later calls report it unreadable without touching the network instead of refetching on every call (#86).

## [0.6.0] - 2026-11-20

### Changed
- full-test-gate keeps its records in `${CLAUDE_PLUGIN_DATA}/full-test/` (`FULL_TEST_STATE_DIR` still overrides; without the variable, `~/.claude/state/testing/full-test/`). The first run after the update copies `~/.claude/state/full-test/` there once and leaves it as the backup, and the `run` command the hook prints starts with `CLAUDE_PLUGIN_DATA=...` so a run from Bash records where the hook reads (#83).
- `full-test-gate.py run|status` run from Bash without this plugin's `CLAUDE_PLUGIN_DATA` say on stderr that they are not using the hook's records (#83).
- testcase-generator names where the test cases go: next to the repo's existing test-case files, else `docs/testcases/<topic>.md`, or the session scratchpad when they are only to be read (#83).

## [0.5.0] - 2026-11-17

### Changed
- full-test-gate reads `.claude/full-test.json` from the default branch (`origin/<default>`), not the working tree, so a branch can no longer change the `command` that records a pass or drop a `gate` regex that blocks its own release. A repo whose default branch has no config is not opted in. Without an `origin` remote the working tree is read (with a note on stderr). The default branch is the local `origin/HEAD` when the ref it names exists locally; otherwise (none, or dangling after a prune) origin is asked once (5 s, no prompt) and a success is kept as the local `origin/HEAD`, while a failure is kept for an hour so the hook does not wait on every call. `origin/main` / `origin/master` is never guessed. Git variables that select a repository (`GIT_DIR` and the like) are ignored; when the default branch cannot be told, the hook neither gates nor records (stderr says so). The config source and the comparison base use the same default branch, and the test command runs with the same git environment. A config that is on the default branch but cannot be read (a partial clone offline, say) is not gated, with a note on stderr. A missing `origin/<default>` is fetched once into that ref (#77).

### Added
- `full-test-gate.py run --working-tree` runs the working tree's config, to try a new one before merging it. It never records a pass.
- `tests/` with a regression test for full-test-gate (run by CI through `tests/run-all.sh`).

## [0.4.0] - 2026-11-17

### Added
- testcase-generator: a section "Beyond example cases" with property tests (round-trip, invariant, idempotency, equivalence; fast-check, Hypothesis, proptest; when to propose them), differential tests for migrations (same inputs through old and new, normalized differences, a list of approved differences), and a test-cost policy (flaky tests train reruns, slow tests get run less; propose deterministic tests and mark heavy ones "run before commit / before PR"). The idempotency perspective in `perspectives-common.md` points to it.

## [0.3.1] - 2026-10-13

### Removed
- testcase-generator: the eval set (`evals/`) is no longer shipped. The maintainers keep it locally.

## [0.3.0] - 2026-10-12

### Removed
- The top-level `bin/` directory (`full-test-gate`, `testcase-lint`), so the plugin can be added to a claude.ai marketplace. The bare `full-test-gate` / `testcase-lint` commands are no longer on PATH.

### Changed
- full-test-gate runs as `python3 "<plugin root>/hooks/full-test-gate.py" run|status`. The SessionStart notice and the PreToolUse deny reason print that command with the absolute path; the README uses `${CLAUDE_PLUGIN_ROOT}`.
- testcase-generator: the manual hook check pipes into `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/testcase-lint.py"`. The `command -v testcase-lint` wiring probe is gone; the manual run is the check.

## [0.2.1] - 2026-10-11

### Fixed
- testcase-lint: files whose Gherkin uses Japanese keywords (`シナリオ:`) are checked too (they were skipped because only `Scenario` was looked for).
- testcase-lint: English vague words match as whole words in any case, so `Properly` is caught and `incorrectly` no longer blocks; Japanese words still match as substrings.
- testcase-generator: eval case 0 accepts "Not applicable" perspectives (with a one-line reason), as SKILL.md requires.

## [0.2.0] - 2026-10-11

### Changed
- Messages, skill bodies, references, comments and tests are now in English. Japanese stays only in the skill descriptions' trigger phrases, in data the features need (patterns that match Japanese text, fixtures for Japanese input) and in `README.ja.md`.
- testcase-lint: the vague-word list in the style guide (`lint:vague-words`) now also blocks the English words "correctly", "appropriately", "properly", "without problems", "reasonably" and "works normally". The Japanese words are still blocked
- testcase-generator: the output section headings are now English (`## Scope`, `## Perspective decisions`, `## Test cases`, `## Self-check`, `## Execution path`, `## Points to confirm`, `## Proposed additions to the common perspectives`), and the section contents are written in the user's language

## [0.1.4] - 2026-10-11

### Changed
- testcase-generator：`codebase-doctor` の入ったプラグインの名前を devtools から repo-setup に直した

## [0.1.3] - 2026-10-10

### Changed
- testcase-generator：codebase-doctor が devtools プラグインのスキルだと書き添えた

## [0.1.2] - 2026-10-10

### Changed
- testcase-generator：eval の入力から私的なプロジェクト名・関数名を外し、`<your-project>` で当てはめる形にした

## [0.1.1] - 2026-10-06

### Fixed
- full-test-gate：`base` を設定していないときの比較先を `origin/main` 固定から既定ブランチにした。origin に問い合わせ、繋がらなければ手元の origin/HEAD、それも無ければ `origin/main`（無くて `origin/master` があればそちら。guards と同じ）。通知と止めるときのメッセージも、その比較先の名前を出す
- full-test-gate：origin が既定ブランチを変えて手元に `origin/<既定>` がまだ無いときは1回だけ取ってくる（5 秒で打ち切る。取れなければ手元の origin/HEAD を使う）。比較できないとき（ref が無いなど）を「変更 0 件」と取り違えず、`status` と開始時の通知でそう伝える。`run` は比較先が読めなければ記録しない
- full-test-gate：`git fetch` に渡すブランチ名の前に `--` を置き、`-` で始まる名前がオプションとして読まれないようにした

## [0.1.0] - 2026-10-06

### Added
- workflow プラグインから `testcase-generator` と `testcase-lint`、guards プラグインから `full-test-gate` を移した（中身は変えていない）
