# Changelog

Changes to the workflow plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are plugin.json's `version`.

## [0.24.0] - 2027-01-02

### Added
- pr-review-triage: step 4.5 looks for the example the agent copied, and for other copies, after a finding is accepted. The example is fixed first; the response table's action column says what was found (#221).
- dev-flow: step 3 does the same when the user corrects something Claude wrote (#221).
- context-diet: a table of when to question a rule (a new model generation, a mistake that recurred, rules that contradict each other or describe something gone) and what to run (#220).

### Fixed
- dev-flow-gate: the repo (`-R`, `--repo`, `GH_REPO`), the PR or issue, and the head branch of a `gh` call are read when they are variables set in the same command. A variable copied from another keeps the value it had when it was assigned (`A=$N; N=6` leaves `A` alone), for the body file too. Before, `R=<owner/repo>; gh pr merge 12 --repo $R` passed without `## Result`, and `gh pr create --repo $R` skipped the local-checks gate (#291). A variable whose value cannot be told (set by `read` or `for`, in a pipeline or in arithmetic, or changed by the loop around the call) stays as written, a subshell's assignments end with it, and `bash -c '...'` gets only exported variables. orchestrator-report and issue-goals read the repo the same way and are fixed with it.

## [0.23.5] - 2027-01-02

### Fixed
- pr-review-triage: `classify.sh` reads the paths git puts in quotes (any path with non-ASCII characters, under the default `core.quotepath`). A docs-only diff with such a path was rated heavy (#282).
- dev-flow-gate: `gh pr create --body-file` and `gh issue edit --body-file` are read when the path uses a variable assigned in the same command, or `~`. When the body file of a PR cannot be read, the message names the path and the reason; for a missing file it says to write the file in an earlier command, because the hook runs before the command does (#282).
- dev-flow: step 4 says to write the body file in one call and create the PR in the next (#282).

## [0.23.4] - 2027-01-02

### Fixed
- pr-review-triage and the review-and-fix command: the commands for `detect-bots.sh`, `classify.sh` and `agent-review.sh` quote the script's path, so they run when the plugin's path has a space or a `$` in it, as it can when the Claude desktop app loads the plugin (#279).

## [0.23.3] - 2027-01-01

### Fixed
- dev-flow-gate: a PR created or merged through `gh api` is checked like one created or merged with `gh pr create` / `gh pr merge` or the connector: the body markers, the wait for review, and `## Result` before the merge. Before, both passed unchecked, and `gh api` is how a cloud session does them (GitHub refuses GraphQL there, and `gh pr` with it). Reading or updating an issue through `gh api` counts as confirming or writing `## Result`. `GET` calls are not blocked. The pr-checks gate sees these creations too (#275).
- issue-goals and issue-writeback ask GitHub over REST instead of `gh api graphql` / `gh pr view`, so they also work in a cloud session. issue-goals takes each of its two lists from the 100 latest issues and PRs together (before: 100 and 50 issues) (#275).
- knowledge-freshness: in a cloud session the default targets leave out `~/.claude/skills`. The skills there came with the cloud image and the user cannot edit them (#275).

### Added
- README: how to set the time zone of now-context in a cloud session (#275).

## [0.23.2] - 2026-12-23

### Fixed
- artifact-ledger: Artifacts published through the `claude-artifacts` MCP server (`publish_files`, `publish_version`, `edit_version`, `create_from_type`) are recorded in `.artifacts/ledger.jsonl`, and `list_artifacts` syncs the update dates of ids already there. The hook ran for the built-in `Artifact` tool only (#256).

## [0.23.1] - 2026-12-22

### Changed
- knowledge-freshness: the advice after the list is one sentence instead of five lines, and the hook stays silent after a compaction: the list is a reminder, and once per start or resume is enough.
- issue-ops: the note on what MCP can't do names all three gaps (Status lanes, issue dependencies, field definitions). It said Status lanes were the only one, against the sections above it.

## [0.23.0] - 2026-12-21

### Added
- issue-goals hook: right after an issue is created (connector `issue_write` create or `gh issue create`) without a parent, shows Claude the repository's open top-level issues with sub-issues (children done/total) and the issues created in the last 30 days with no parent, up to 10 of each (only issues by the owner, members and collaborators, since titles reach Claude's context), and asks it to attach the issue to a goal, propose a goal for a series of 3 or more, or leave it standalone. One `gh api graphql` call; a created URL counts only when it is in the repository the create named and GitHub returns the issue; silent when the issue has a parent, when the write or `gh` fails, or when there is nothing to list. Never blocks, keeps no state (#249).
- issue-ops: the issue hierarchy section names the hook (#249).

## [0.22.0] - 2026-12-17

### Added
- dev-flow: when a diff adds an outside call (HTTP, a database, a queue, a cloud API, a credential or certificate) or a new error path, the PR body now says which log line would let someone find the cause if it fails, and whether it carries enough to find it without logging user content. "None" is an accepted answer for the reviewer to judge. Diffs with neither are not asked (#230).

## [0.21.0] - 2026-12-08

### Added
- dev-flow: what counts as a structural change now depends on the repo type. A repo with a `.claude-plugin/` manifest at the root or under `plugins/*/` keeps the existing list; any other (application) repo defaults to a change to a component's responsibility, to dependency direction, to a public contract, or to how the software is distributed. A `structural-change:` line in the repo's CLAUDE.md (or AGENTS.md) replaces the default list and the "Not covered" exceptions; it is read from the default branch (the local one when there is no `origin`), never from the working tree (#179).
- dev-flow: a change made to test a hypothesis states the hypothesis, its scope and the condition for adopting or reverting it in the PR body, and every PR body carries one line `Nearest existing feature: <name or path> — reuse / extend / new (<why>)`. The dev-flow-gate hook checks neither (#179).

## [0.20.0] - 2026-12-08

### Added
- weekly-orchestrator-base: a progress answer now has two parts: the goal overview first (including which next steps can run in parallel while work waits on the user's check), then a "Waiting on you" list (0 items is stated too) of open PRs awaiting the user's review or merge decision, decisions put to the user and documents awaiting confirmation, urgent ones first, each with a link the user can open and a recommendation where there is one. The answer carries no opening verdict, risk section or work narration.

## [0.19.2] - 2026-12-06

### Fixed
- dev-flow and pr-review-triage give the git commands Claude runs with fully qualified refs (`git show refs/remotes/origin/<default branch>:…`, `git diff refs/remotes/origin/<base>...HEAD`), so a tag named `origin/<branch>` cannot stand in for the remote-tracking branch. The same goes for the `git log` example in commit_gate.py's header (#152).

## [0.19.1] - 2026-11-26

### Fixed
- pr-review-triage's `detect-bots.sh` reads the local `origin/HEAD` without a network call only while origin has confirmed it and the branch it names has not moved since (`<git common dir>/detect-bots-origin-head` holds the name and commit). After a fetch moves that branch, for example a branch pushed under the old default's name once the default was renamed and the old branch deleted on origin, the next call asks origin once, so the pushed branch no longer supplies the `review-*:` lines. When origin cannot be reached then, the local answer is kept. The first call after this update asks origin once per clone, and so does the first call after each fetch that moves the default branch (one `ls-remote`, about half a second against GitHub); a locally set `origin/HEAD` is reset to origin's answer whenever origin is asked; within an hour of a failed network attempt by the same check origin is not asked and the local answer is kept. The stamp records the branch as it was before origin was asked, so a fetch that moves it meanwhile makes the next call ask again; a failed blob probe (git before 2.46 rejects a missing tip) counts as not local (#86).
- `detect-bots.sh`: a fetched tag or branch named `origin/<default>` no longer hides a valid `origin/HEAD`: `symbolic-ref` is read in full and `refs/remotes/origin/` stripped, instead of `--short`, which printed `remotes/origin/<default>` and made every call ask origin (#86).
- `detect-bots.sh`: the 5-second limit on a network git call now covers its children. git runs in its own process group, which is killed on timeout, so an ssh child that keeps the output pipe open no longer holds `$(...)` (a transport hanging 40 s made one run take 80 s) (#86).
- `detect-bots.sh`: in a partial clone (`--filter=blob:none`) whose `CLAUDE.md` / `AGENTS.md` blob is not local, the blob is fetched with a 5-second limit and a failure is cached for an hour like a failed default-branch lookup, so later calls report it unreadable without touching the network instead of refetching on every call (#86).

## [0.19.0] - 2026-11-25

### Removed
- The `decision-capture` hook (`hooks/decision-capture.py`, `hooks/_decision_judge.py`) and its `UserPromptSubmit`, `PostToolUse` (`AskUserQuestion` / `Bash`) and `Stop` entries in `hooks/hooks.json`. The feature is incomplete: the decision inbox it was meant to feed does not exist yet, and it will come back redesigned. Settings saved for its userConfig keys (`decision_capture`, `decision_register_command`, `decision_stop_limit`, `decision_judge`, `decision_judge_threshold`, `decision_openai_api_key`, `decision_typesafe_api_key`, `decision_google_api_key`) are now ignored, and files it left under `${CLAUDE_PLUGIN_DATA}/decision-capture/` are no longer read or cleaned up.
- `tests/test-decision-capture.sh`, `tests/eval-decision-judge.py` and `tests/fixtures/decision-capture/`.

## [0.18.0] - 2026-11-24

### Added
- New hook `decision-capture` (`hooks/decision-capture.py`, on `UserPromptSubmit`, `PostToolUse` for `AskUserQuestion` / `Bash`, and `Stop`). Off by default. When the last reply asks the user to decide something in prose and the turn neither used AskUserQuestion nor ran the configured registration command, `enforce` blocks Stop once (offering AskUserQuestion, the registration command and a `dismiss` command) and `observe` only records it. It passes on `stop_hook_active`, a turn it already blocked, and a scratchpad working folder, and goes quiet in a session for 12 hours after `decision_stop_limit` dismissals in a row. State is per session in `${CLAUDE_PLUGIN_DATA}/decision-capture/`. Always exits 0.
- `hooks/_decision_judge.py`: `asks_decision(text, backend)` with a local `regex` judge (the default; Japanese and English patterns on the last six lines; sends nothing out) and three opt-in model judges, `openai` (OpenAI Decisions API), `typesafe` (TypeSafe Jev) and `google` (Gemini Decisions API), each with its own default threshold (0.9, 0.97, 0.8). A model judge sends only the last 1500 characters, only past a loose pre-filter, with a 2-second timeout, and falls back to `regex` on a missing key or any error.
- userConfig `decision_capture`, `decision_register_command`, `decision_stop_limit`, `decision_judge`, `decision_judge_threshold`, and the sensitive `decision_openai_api_key`, `decision_typesafe_api_key`, `decision_google_api_key`.
- `tests/test-decision-capture.sh`: a prose question blocks once, `stop_hook_active` and a second Stop in the turn pass, AskUserQuestion and the registration command pass (another command of the same tool does not), `off` writes nothing, `observe` records without blocking, dismissals in a row stop blocking until AskUserQuestion resets the count, a model judge without a key falls back to `regex`, and broken input exits 0.
- `tests/eval-decision-judge.py` and `tests/fixtures/decision-capture/ask_dataset.json`: scores a judge against hand-labelled real replies with proper nouns and private details rewritten. The README lists how each default threshold was measured.

## [0.17.0] - 2026-11-24

### Added
- rate-limits mod: `seven_day` in `/tmp/claude-<uid>/rate-limits.json` also carries a weekly surplus projection as of its `seen_at`: `burn_rate` (% per hour so far this week, the weekly average while under an hour has passed), `projected_surplus` (`(100 - used) - hours_left × burn_rate × 1.2`) and `stage` (`high` ≥ 30, `low` ≥ 15, else `none`). Recomputed on every write; none for a window whose reset has passed. `used_percentage`, `resets_at` and `seen_at` are unchanged, and `five_hour` is unchanged.
- `hooks/rate-limits.test.ts`: high, low and no surplus, the measured fields kept as they are, and no projection after the reset.

## [0.16.0] - 2026-11-24

### Added
- issue-ops: `scripts/stale_body_check.py measure --repos <owner/repo> …` flags open issues whose body looks stale, read-only: (A) the body's first non-empty line names a fiscal-year or round token (「令和N年度」, 「YYYY年度」, 「第N回」) that the title lacks, and (B) a 「YYYY-MM-DD 時点」 ("as of") date older than 60 days. `--show` lists the suspects, `--json` prints JSON, and a repo that cannot be listed (or a `gh` call that hangs past 60 s) is an error with exit 1, not zero issues. It never writes to GitHub.
- issue-ops: a "Checking for stale bodies" step that runs it.
- `tests/test-stale-body-check.sh`: a heading left on the previous year and round is the one check-A suspect, the corrected body that mentions the previous round further down is not flagged, an old "as of" date is a check-B suspect, an unlistable repo and a hanging `gh` exit 1, and the script has no write calls.

## [0.15.0] - 2026-11-24

### Added
- New hook `now-context` (`hooks/now-context.py`, `UserPromptSubmit`): adds one line with the current date and time, `[now] YYYY-MM-DD (Day) HH:MM <zone>`, to every prompt. The session context carries the date but not the time. The day name is English whatever the locale. Always exits 0.
- userConfig `timezone`: the IANA time zone for that line. Empty means the system time zone; a name that does not resolve falls back to the system time zone with a note on stderr.
- `tests/test-now-context.sh`: one line of output, the hour with `timezone=UTC` against `date -u`, the system zone when empty, and exit 0 with an invalid zone.

## [0.14.0] - 2026-11-24

### Added
- New agent `acceptance-verifier` (`agents/acceptance-verifier.md`, invoked as `workflow:acceptance-verifier`): a read-only check of a PR or deliverable against its acceptance criteria. It reads each linked issue in its own repo with `--repo` and `--json` (bare `--comments` prints nothing on an issue with no comments), fetches review bodies, inline comments and conversation comments with `--paginate` and compares the root inline comments with GraphQL `reviewThreads.totalCount`, sorts each finding against the code, runs the tests itself with caches off, judges whether the tests represent production data, never prints a secret's value, re-checks right before writing, and returns a fixed-format report in its final response (progress only goes to `main` through `SendMessage`).
- pr-review-triage: before the merge decision, run `acceptance-verifier` on the PR when a linked issue has acceptance criteria (every linked issue, in any repo), and re-check its ❌ rows before deciding.

## [0.13.0] - 2026-11-24

### Added
- weekly-orchestrator-base: `scripts/cycle.py` computes a cycle issue's title, week and body in one place: `resolve` (the cycle a day or instant belongs to), `new` (the body built from `references/plan-section.md`; `--prev` builds the cycle a week after a closed one, resolved like any other day so a previous title off the anchor weekday still gives the workflow's title, and carries its unchecked minimum bar; `--into` replaces only a `Draft` plan section of an existing issue and refuses a `Confirmed` one, one without a Plan status line, another title or a body without the markers), `exists` (an issue with exactly the title, open or closed, from the issue list rather than the search index; a list that fills `--limit` without a match is an error, not "no such issue"), `boundary` (`Tally start`, then `Cutoff` / `Submitted` with a time, then the close time), `refs` (bare `#N`) and `cron`. It prints only; writes still follow issue-ops.
- weekly-orchestrator-base: `scripts/survey.py` gathers the situation through `gh` / GraphQL (no GitHub MCP): the cycle and its Plan status, where the previous cycle ended, goals with children done, open children waiting for a design review and the last child update (a parent in another repo is never matched by number alone), issues under no goal, minimum-bar candidates (Start/Target date, Priority), open PRs, the previous cycle's leftovers, and warnings (an open-PR or issue list that fills its limit, `Arch Review: Pending`, a goal with more children than it read, 100 or more open issues, a missing or still-open cycle issue, the workflow pinned to another plugin version).
- weekly-orchestrator-base: `scripts/create-cycle-issue.sh`, what the weekly-issue workflow runs: builds the issue with `cycle.py`, skips when an issue has exactly its title (and stops when the list cannot be read), creates it, and sets the config's Issue Fields best effort (a failure to read the new issue's id or to set the fields only warns). A title whose date does not exist (`2026-02-30`, `W99`) is not a cycle issue, and a PR's `owner/other#N` or a closing reference in another repo is not linked to this repo's `#N`.
- weekly-orchestrator-base: a repo's differences (title format and older formats, anchor weekday and lead days, timezone, period, `Cutoff` or `Submitted`, goal marker, extra repos, headings added inside the plan section, a footer, Issue Field names and values) go in `.claude/weekly-orchestrator.json`; `references/config.md` lists the keys and defaults. Without the file the base defaults apply.
- New skill `weekly-orchestrator-setup`: sets up a repo's orchestrator once. `scripts/scaffold.py` places a project orchestrator skill template, `.github/workflows/weekly-cycle-issue.yml` (cron computed from the config's timezone, scripts pinned to the plugin release with `ref: workflow--v<version>`) and a "Weekly plan" section in `AGENTS.md` / `CLAUDE.md`, and never overwrites.
- `tests/test-weekly-orchestrator.sh`: the cycle a day belongs to, the next cycle's title equal to the title resolved a week later for every weekday and three cycle shapes, no date arithmetic in the workflow, dedup by exact title, carry-over, splicing and its refusals, the boundary read order, legacy titles, config errors, the survey against hand-written GraphQL fixtures (goal marker from config and its fallback, warnings), and the scaffold and its version pin.

### Changed
- weekly-orchestrator-base: SKILL.md lists the scripts and the config, step 1 starts from `survey.py`, step 5 builds the next cycle with `cycle.py`, and "What the project skill adds" says which parts now live in the config.

## [0.12.4] - 2026-11-23

### Fixed
- dev-process: `agent-review.sh` reports a reviewer that exits non-zero, or writes no output file, as a failed review. It prints `❌ <Reviewer> review FAILED (<reason>)` with that reviewer's output labelled as an error instead of under its review heading, still prints the other reviewer's findings, and exits 1. Before, it judged success by whether the output file existed, and CodeRabbit's file holds its error text, so a failed run (an authentication error, for example) was printed as a finished review; a missing Codex file stopped the script before CodeRabbit's findings were printed. Codex's console output now goes to `.context/workflow/logs/<timestamp>_codex[_<title>].log` (was discarded), and a failed Codex run shows its last 20 lines. When both reviewers succeed, the output is unchanged (#106).
- dev-process: `review-and-fix` Phase 2 checks for a failed review first, tells the user which reviewer failed and asks whether to re-run Phase 1 or continue with the other reviewer's findings, before any finding is assessed or a fix plan made (#106).

### Added
- `tests/test-agent-review.sh`: runs `agent-review.sh` with stub `codex` and `coderabbit` commands: both succeed (output byte-for-byte as before), CodeRabbit exits 1 with an error text, Codex exits 1 with an error on stderr and no file, and Codex exits 0 without writing its file (#106).

## [0.12.3] - 2026-11-20

### Fixed
- artifact-ledger records the icon of a publish again. It read only `tool_input.favicon`, which the Artifact tool now marks deprecated in favour of `icon`, so new rows had no icon and `index.html` showed the default glyph. It now records `icon`, or `favicon` when a payload has only that, under the ledger's existing key `favicon`, so rows already in a ledger render as before (#122).
- session-wrap's `survey.py` raises `UNPUSHED` for a branch with no upstream that has commits not on origin's default branch (read through the local `origin/HEAD`, as the other hooks do). Before, a never-pushed branch got no flag. With no `origin/HEAD` (no remote, or never set) it is still not raised and the git line says the default branch is unknown; SKILL.md step 3 says what to do then (#123).

### Added
- `tests/test-artifact-ledger.sh`: rows for a publish with `icon`, with only `favicon`, with both and with neither, a redeploy that omits the icon, an older ledger row with `favicon` rendering after an index rebuild, and the response's `path` taking precedence in `src_path` (inside and outside the project, no absolute path written) (#122).
- `tests/test-session-wrap-survey.sh`: rows for a branch with no upstream with and without commits of its own, a remote whose default branch is `trunk`, no `origin/HEAD`, and no remote at all (#123).
- `tests/test-classify.sh`: runs pr-review-triage's `classify.sh` on real diffs from a throwaway clone, one row per rule with inputs just inside and just outside each boundary, plus renames from a real `git mv` judged by the new name (#126).

## [0.12.2] - 2026-11-20

### Added
- `tests/test-session-wrap-survey.sh`: runs session-wrap's `survey.py` against throwaway clones with and without leftovers (a tracked edit, an untracked file, an unpushed commit, an issue read through the real issue-writeback hook and not written back, an open PR) and checks the flags it raises (#116).

## [0.12.1] - 2026-11-20

### Fixed
- artifact-ledger hook failed at import on Python 3.9 (`str | None` in an annotation raised `TypeError`), so on a stock macOS `python3` no Artifact was ever recorded. It now loads on 3.9 and appends the ledger line (#114).

### Added
- `tests/test-artifact-ledger.sh`: feeds the hook an Artifact publish payload and payloads it does not handle, on `/usr/bin/python3` where present (#114).

### Changed
- README: the minimum Python version is 3.9 (#114).

## [0.12.0] - 2026-11-20

### Changed
- Hook state moves to `${CLAUDE_PLUGIN_DATA}/<feature>/`: issue-writeback and handoff (`HANDOFF_STATE_DIR` still overrides) leave `~/.claude/state/`, and every hook falls back to `~/.claude/state/workflow/<feature>/` when the variable is unset (was `~/.claude/state/<feature>/` for dev-flow-gate, orchestrator-report, commit-gate and checks). One resolver, `hooks/_state.py`, decides it for all of them and for session-wrap's `survey.py`. The variable is used only when it names this plugin's directory, because a Bash call can carry another plugin's value (#83).
- On the first run after the update, issue-writeback, handoff and `survey.py` copy `~/.claude/state/issue-writeback/` and `~/.claude/state/handoff/` to the new place once (only when the new directory does not exist yet) and leave the old directories as the backup (#83).
- Commands the hooks print for Claude to run (`issue-writeback.py dismiss`, `handoff.py consume`) and the ones in session-wrap, issue-ops and weekly-orchestrator-base start with `CLAUDE_PLUGIN_DATA=...`, since Bash does not get the variable (#83).
- `/workflow:dev-process:review-and-fix` and `agent-review.sh` write reviews, fix plans and the debug log to `.context/workflow/review/`, `plan/` and `logs/` (were `.context/review/`, `.context/plan/` and `logs/` at the repo root), and the script adds `.context/` to `.git/info/exclude` (#83).
- issue-ops: the body file for `gh issue create|edit|comment` goes in the session scratchpad, not the repository (#83).
- A CLI run from Bash (`handoff.py`, `issue-writeback.py dismiss|status`, `commit_gate.py report`, session-wrap's `survey.py`) that ends up on the `~/.claude/state/workflow/` fallback says on stderr that it is not where the hooks keep their state (#83).

## [0.11.1] - 2026-11-19

### Changed
- weekly-orchestrator-base, session-wrap and issue-ops: one batch produces one pull request (or one `gh-stack` stack), and the PR body lists a `Closes` / `Refs` line per issue. The plan's batch table gets a "PRs" column, planning checks the cycle's PR total against the review tools' hourly limit, the delegation skeleton states how the batch ends, and "one issue = one deliverable" no longer reads as one PR per issue.

## [0.11.0] - 2026-11-19

### Added
- Local checks before the PR (`hooks/checks.py`), off by default (userConfig `pr_checks_gate`: `off` / `observe` / `enforce`; `prChecksGate` in a repo's `.claude/verification.json` on the default branch overrides it). `checks.py run` runs the repo's `prChecks` command, read from the default branch, and records a pass for the tree's fingerprint (the one commit-gate uses) when the command exits 0 and the tree is the same before and after; `run --working-tree` tries the working tree's command and never records; `report` lists PR creations that had no pass. At PR creation, after its own body check passed, dev-flow-gate asks whether the tree has a recorded pass: `observe` logs one line (`pr_head`, `fingerprint`, `had_pass`) and says so, `enforce` denies unless the body has `Local-Checks: none — <reason>`, and lets the next creation through after two denials in a session. It denies only when the PR's repo and head are certainly the directory's origin and checked-out branch; an unknown directory, another repo or head, an unknown default branch, a missing `prChecks` command and an unavailable fingerprint are said and logged, never denied. Passes and the log are kept in the git common dir (`workflow-pr-checks.json`, `workflow-pr-checks.log.jsonl`), because `checks.py run` and `report` are started from Bash, where `CLAUDE_PLUGIN_DATA` is not this plugin's. The untracked file a `gh pr create` call names as its body (`--body-file`) is left out of the fingerprint, also when it was already there at the run and was edited since (`run` records, for up to 10 untracked files, the fingerprint with that one file left out). A git or gh command earlier in the same Bash call that may move the branch, the tree or gh's default repo, and `gh repo set-default` naming a repo other than origin, are logged as `unresolved`; an error while deciding, or a log that cannot be written, is said in a note and never denies. In `off` it reads the repo's config with two to four local git calls per PR creation and does nothing else (#77).
- dev-flow step 3: record the local run with `checks.py run` where the repo sets `prChecks` (#77).

## [0.10.0] - 2026-11-18

### Added
- userConfig `freshness_targets`: the directories the knowledge-freshness hook checks, as comma-separated `<dir>:<glob>` pairs (`~` expanded), read from `CLAUDE_PLUGIN_OPTION_FRESHNESS_TARGETS`. The default is the three targets it always had, and an empty value falls back to it (#93).
- weekly-orchestrator-base: `last_reviewed` / `review_after` frontmatter (#93).
- README: the artifact-ledger section describes the ledger, the generated index, worktrees and `list` sync (#93).

### Changed
- handoff: the refusal for another repo's entry no longer names a local-only skill; it says to propose a session that starts in a waiting state with whatever mechanism the environment has (#93).
- review-and-fix: the evaluation phase points at `pr-review-triage` instead of repeating its rules (#93).

### Removed
- `commands/dev-process/codex-chat.sh`, which nothing referenced (#93).

## [0.9.0] - 2026-11-17

### Added
- commit-gate hook (`hooks/commit_gate.py`), off by default (userConfig `commit_gate`: `off` / `observe` / `enforce`; `commit_gate_verifiers` for the skill names that count). It records verifier skills as they run (typed, through `UserPromptExpansion`, or through the Skill tool), ties them at the end of the turn to a fingerprint of the working tree against `merge-base(HEAD, origin/HEAD)`, and at `git commit` checks the message's `Verification:` trailer against that record. `observe` never blocks; `enforce` blocks missing or stale evidence and unbacked trailers, and lets the next commit through after two blocks in a session. A repo's `.claude/verification.json` on the default branch overrides the mode and verifiers; the working tree's copy is ignored when the repo has an `origin` remote (without one, the working tree is read). Commits whose target repo cannot be told statically (`cd`/`-C` to a variable, `cd -`, `GIT_DIR`, `--git-dir`) are never judged against the session cwd and never blocked: with the gate on they are logged as `unresolved`; `$PWD`, `$(pwd)` and `$(git rev-parse --show-toplevel)` are followed. A commit made by a command the check did not read as one (`make`, `eval`, aliases) is logged once as `committed` with `unseen: true` when the hook input has `duration_ms`. A `commitGate` value that is not a mode is logged as `config_invalid` when the gate is on. The per-call path makes no network call; session start asks origin for its default branch only when the local `origin/HEAD` is missing and the gate may apply (userConfig on, or the repo file at HEAD or in the working tree), with ssh in BatchMode (#77).
- dev-flow step 3: end each commit message with a `Verification:` trailer (#77).

### Changed
- The shell parser that dev-flow-gate used for `gh` moved to `hooks/_shell.py`, shared with commit-gate. It now finds commands after `sh -lc` / `bash -ic` (any short-option cluster with `c`) and after `sh -c --`, and treats `#` as a comment only where it starts a word, so `docs/a#b.md` no longer cuts the rest of the line. A `cd` inside `( … )` now ends with the subshell, `pushd` / `popd` keep a stack, `env -C <dir>` is followed, and `cd "$PWD"`, `cd "$(pwd)"` and `cd "$(git rev-parse --show-toplevel)"` are followed.

## [0.8.0] - 2026-11-17

### Changed
- pr-review-triage: `detect-bots.sh` reads the `review-*:` lines from CLAUDE.md / AGENTS.md / .claude/CLAUDE.md on the default branch (`origin/<default>`), not the working tree, so a PR cannot pick the tools that review it. A line a PR adds or changes takes effect once it is merged and the local `origin/<default>` is fetched. When no file on the default branch has the line, userConfig and then the default apply; the working tree is read only when the repo has no `origin` remote (with a note on stderr). The default branch is the local `origin/HEAD` when the ref it names exists locally; otherwise (none, or dangling after a prune) origin is asked once (5 s, no prompt) and a success is kept as the local `origin/HEAD`, while a failure is kept for an hour so the hook does not wait on every call. `origin/main` / `origin/master` is never guessed. Git variables that select a repository (`GIT_DIR` and the like) are ignored; when the default branch cannot be told, it exits 4 (stderr says so). A missing `origin/<default>` is fetched once into that ref. When `origin/<default>` or a file on it cannot be read (a partial clone offline, say), the repo's lines are skipped with a note on stderr instead of falling through to the next file (#77).

## [0.7.4] - 2026-11-17

### Added
- dev-flow step 3: run the repo's verification skill (`.claude/skills/verify-*`) before committing and keep its evidence for the PR body; stop and bring in the user if the check still fails after a third fix round once the assumption has been checked; flaky tests are not skipped, slept around or retried, and are deleted with the reason in the PR body when the root cause can't be found.
- pr-review-triage: the response table gets a severity column (Important / Nit / Pre-existing); a Pre-existing finding is not fixed in the PR and gets a disposition under `## Out-of-scope notes`.
- pr-review-triage step 6: below the re-review threshold, reread the fix commits' diff (`git diff <reviewed sha>..HEAD`) before the merge decision and record the checked head commit and result in one line in the PR body (no extra bot request). When a re-review is requested, the previous round's response table goes to tools that accept prompt text (Codex takes only a one-line English summary).

## [0.7.3] - 2026-11-17

### Fixed
- hooks/rate-limits.ts and rate-limits.test.ts type-check again under Claude Code 2.1.323+, where `claude plugin validate --strict` fails on TypeScript findings: `Engine` is now `EngineInterface`, and the test's `process.run` results carry the now-required `isStdoutTruncated` / `isStderrTruncated`. No runtime change.

## [0.7.2] - 2026-10-30

### Added
- dev-flow step 3: a "Bug fixes" block (make the bug happen first; when a cheap test reaches it, write the test first and see it fail for the bug's reason; after two failed fixes on the same assumption, write the assumption down and check it directly; no guards, retries or swallowed errors without evidence, and revert what a disproved hypothesis led to) and a "Why the change is safe" block (state in the PR body the single fact the change's safety rests on and how far it was checked; read the PR that added a guard, retry or timeout before removing or loosening it).
- dev-flow: the step 3 row of the 9-step table points to "Bug fixes" and "Why the change is safe", and step 4 asks for the safety fact in the PR body (not checked by the hook).
- dev-flow step 2: a design sent for a GO includes at least one structurally different alternative, why it lost and a recommendation, and is checked for hand-synced lists, two ways to do one job and state with more than one writer.

## [0.7.1] - 2026-10-18

### Added
- weekly-orchestrator-base: the plan section gets a "Goal progress" table above "Target goals": every open goal, one row each (children done, current work, next move or blocked reason), rebuilt from the goal list each cycle, with blocked goals kept as rows and lines of work tracked outside issues allowed. Target goals is the subset chosen for the cycle.
- weekly-orchestrator-base: progress questions are answered from Goal progress, not from "Resume point" or the batches; once the minimum bar is met with capacity left, the orchestrator proposes the next child of a goal that is not blocked; receiving a result also updates Goal progress. A plan section written before the table existed gets one built from the goal list when progress is asked or after a `/clear`.

## [0.7.0] - 2026-10-15

### Added
- orchestrator-report hook (PostToolUse): when a session creates or updates a PR or writes to an issue (connector or `gh`), and the repository written to (matched by each session folder's `origin`) has exactly one running session whose title starts with `🎯` that is not this session, it tells Claude to send that orchestrator a one-line report with SendMessage. Once per PR / issue per session; skipped in cloud (`CLAUDE_CODE_REMOTE=true`) and Claude Projects (`CLAUDE_CODE_PROJECTS_SESSION=1`) sessions. It finds the orchestrator with `claude agents --json`, so nothing is reported while the orchestrator's process is not running.
- weekly-orchestrator-base: how the orchestrator session is kept (one per repository, title starting with `🎯 <repo>`, the user clears it with `/clear`, reports from sessions it did not start, no session starts in turns begun by another session's message, Claude Projects), and defaults for repos without a project orchestrator skill (weekly cycle, `Orchestrator: <repo> <YYYY>-W<ww>` issue title).

### Changed
- weekly-orchestrator-base: work that produces a PR goes to a child session and read-only investigation or verification to a subagent. The plan section's "Handover" field became "Resume point".
- weekly-orchestrator-base: the design-review exclusion no longer assumes a specific issue field (`Arch Review: Pending` is now only an example of how a project may mark it), and the reason for winding down finished child sessions is stated generally.

### Fixed
- dev-flow-gate (and orchestrator-report, which reuses its gh parsing): in `gh issue close` / `gh pr close`, `-c` / `--comment` now take a value, so `gh issue close -c "<comment>" 12` resolves issue 12 instead of reading the comment as the selector. `--reason` and `--duplicate-of` are also treated as value options. In `issue view`, `pr view` and `pr review`, `-c` stays a switch.

### Removed
- weekly-orchestrator-base: handing over to a successor orchestrator session, including the successor prompt template and the successor-only triggers. The same session is cleared with `/clear` and resumes from the plan section.

## [0.6.3] - 2026-10-15

### Changed
- session-wrap and weekly-orchestrator-base use Claude desktop's `start_session`, which replaced `spawn_task`. session-wrap puts the next steps on `start_session` cards (`initiation: "own_initiative"`) without asking in text first, since the card is where the user approves, and lists each card's title and task_id in the final report. weekly-orchestrator-base starts batches from the confirmed plan with `user_asked` and ones it adds itself with `own_initiative`, writes `start_session <name>` in the Run via column, and can start the successor with `context: "fork"`. `start_session`'s turn-end notices carry only the first 400 characters, so full reports still come by SendMessage.

## [0.6.2] - 2026-10-13

### Added
- runbook: on a session's first browser or computer-use operation, the PostToolUse hook tells Claude how to capture it: start a `gif_creator` recording for Claude in Chrome (to attach with `new --gif`), or note the key steps for tools that cannot record. The Stop reminder came too late to start a recording.

## [0.6.1] - 2026-10-13

### Removed
- context-diet, dev-flow, issue-ops, pr-review-triage, session-wrap and weekly-orchestrator-base: the eval sets (`evals/`) are no longer shipped. The maintainers keep them locally; context-diet, pr-review-triage and the README no longer tell you to run them.

## [0.6.0] - 2026-10-13

### Added
- choice-board: a skill for deciding on 10 or more items. Each item becomes a row on a board Artifact (one per project) with its options, the recommended one marked, and a memo; choices are saved to the Artifact database and read back with `ArtifactData`. A row can carry the item's current text (`source`), which opens in a side drawer when the row name is clicked. Template in `assets/board.html`, design rules in `references/design.md`.

## [0.5.0] - 2026-10-12

### Removed
- The top-level `bin/` directory (`handoff`, `issue-writeback`, `runbook`), so the plugin can be added to a claude.ai marketplace. The bare `handoff` / `issue-writeback` / `runbook` commands are no longer on PATH.

### Changed
- The CLIs run as `python3 "<plugin root>/hooks/<name>.py" <subcommand>`. Hook messages (the handoff SessionStart injection, the issue-writeback and runbook Stop messages) print that command with the absolute path; skills and READMEs use `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/<name>.py" ...`.
- tests: `test-handoff.sh` and `test-issue-writeback.sh` run the printed `consume` / `dismiss` command as printed; `test-runbook.sh` checks that the Stop message names the hook script.

## [0.4.1] - 2026-10-11

### Fixed
- context-diet: the inventory proposal (criteria.md rule 11) now groups only connectors and personal skills, matching SKILL.md; plugin and account-side skills are left out because `skillOverrides` has no effect on them (a plugin can be disabled through `enabledPlugins` as a separate topic; account-side skills have no known lever).
- context-diet: the docs now give the real default for the index average line length (120 chars; they said 100).
- context-diet: `measure.py`'s `tokens_estimate` divides by 4 when more than 70% of the always-loaded bytes are ASCII, else by 3 (it always divided by 3, which assumed Japanese text).
- weekly-orchestrator-base: the batch-table step now says to fill in Run via and Status before sending, then send (it contradicted itself), and to set Status back if sending fails.
- dev-process: `agent-review.sh` runs `codex exec '/review'` without a hardcoded Japanese output directive.
- dev-process: `review-and-fix` explains why `agent-review.sh` needs sandbox access to `~/.codex` (the codex CLI writes session state there) and prefers allowing only that directory via `/sandbox` over `dangerouslyDisableSandbox: true`.
- tests: `test-knowledge-freshness.sh` prints its exit-code, stderr and payload checks as verdict rows that `run-all.sh` counts, so a wrong exit code is now a mismatch, and its fixture lives in a fresh `mktemp -d` directory so concurrent runs don't collide. `run-all.sh` exits non-zero on any mismatch.

## [0.4.0] - 2026-10-11

### Changed
- Messages, skill bodies, references, comments and tests are now in English. Japanese stays only in the skill descriptions' trigger phrases, in data the features need (patterns that match Japanese text, fixtures for Japanese input) and in `README.ja.md`.
- The issue section written at close / before merging a `Closes` PR is now `## Result` (was `## 結果`). dev-flow-gate still accepts `## 結果` and `## Results`.
- The recurring-task handoff section is now `## Notes for next time` (was `## 次回への引き継ぎ`). dev-flow-gate accepts both (it now also counts `## Notes for next time`).
- The PR-body section where Claude records its own review is now `## Review (Claude)` (was `## レビュー（Claude）`). No hook reads it; dev-flow and pr-review-triage still count the old heading in older PRs.
- The PR-body section for out-of-scope findings is now `## Out-of-scope notes` (was `## スコープ外の気づき`). No hook reads it; pr-review-triage notes the old name.
- weekly-orchestrator-base: the `## Result` first-line markers are now `**Cutoff**:` / `**Submitted**:` / `**Tally start**:` (were `**締め**:` / `**提出**:` / `**集計起点**:`), the plan status values are `Draft` / `Confirmed YYYY-MM-DD` (were `未確定` / `確定`), the batch Status values are `Not started` / `Running` / `PR #N` / `Done` / `Blocked (reason)` (were `未着手` / `実行中` / `完了` / `止まっている`), and the plan-section template headings and columns are English. The skill notes the old Japanese values for older cycle issues.
- runbook: new `runbook.md` files get English headings (`## Goal`, `## Prerequisites and inputs`, `## Steps`, `## Branches and pitfalls`, `## Stop points`, `## Verification`, `## Recording`); existing runbooks are untouched. A masked `javascript:`/`data:` URL in `steps.jsonl` is now written as `<N chars>` (was `<N文字>`).
- pr-review-triage: `classify.sh` reason lines are English (e.g. `- Non-document files: ...`, `- Changed lines: 262 > 200`), and `run_evals.sh` prints `==== PASS N / FAIL N ====`.
- handoff: the injected and printed labels are English (`entry:` / `state:` / `next:`); the state file format is unchanged.
- context-diet: `measure.py` breach strings read `<key>: N entries` (was `N件`).
- tests: rows read `(expect X)` and `tests/run-all.sh` ends with `==== N as expected / N mismatches ====` (was `==== 期待どおり N 件 / 食い違い N 件 ====`).

## [0.3.0] - 2026-10-11

### Added
- review プラグイン（0.6.1）を統合した。`pr-review-triage` スキル・`dev-process` コマンド（`/workflow:dev-process:review-and-fix`）・テスト（`tests/test-detect-bots.sh`）と、userConfig `review_heavy`・`review_light`・`review_auto`・`rereview_threshold` をそのまま移した。dev-flow の 5・6 段と同じプラグインで、片方だけ入れて流れが途切れることが無くなる。review を入れていたら外し、設定を workflow の同じキーに入れ直す。review の変更履歴は review を消す前の git の履歴（`plugins/review/CHANGELOG.md`）にある
- 使用枠（5時間・週）を `/tmp/claude-<uid>/rate-limits.json` に書き出す mod（`hooks/rate-limits.ts`）を devtools（今の repo-setup）から移した。書き出し先と形式は変えていない

### Changed
- dev-flow・dev-flow-gate・session-wrap・weekly-orchestrator-base：「review プラグインの pr-review-triage」を同じプラグインのスキルとして書き直した

## [0.2.3] - 2026-10-10

### Changed
- dev-flow：軽い PR の振り分けとマージ提案の条件を、light のレビュー役（`review-light:`）に `claude` が含まれれば `## レビュー（Claude）` がある、ツールが含まれればそのツールすべての結果が揃った（両方なら両方）、にした（review 0.6.1 の `review-light: claude, codex` に合わせた）

## [0.2.2] - 2026-10-10

### Changed
- dev-flow：レビューツールの決め方を review 0.6.0 の名前（`review-heavy:`・`review-light:`・`review-auto:` 行、userConfig `review_heavy`・`review_light`・`review_auto`）にした。4 段（PR を作る）に、ツールの自動レビューが ON のリポ（`review-auto: on`）では PR を作る前に振り分けて、軽い PR は `review:light` ラベルを付けて `gh pr create --label` で作ることを足した。軽い PR のレビューとマージ提案の条件は、light のレビュー役（`review-light:`）が `claude` なら `## レビュー（Claude）`、ツールならそのツールすべての結果、で分けた
- `none`（`review-light: none`・`review-heavy: none`）のときは Claude がレビューし、マージ提案の条件も `## レビュー（Claude）` で判定する（light → heavy に変わった PR も同じ）

## [0.2.1] - 2026-10-10

### Changed
- dev-flow：4 段（PR を作る）に PR の粒度の目安を足した。1 つの issue につき開いている PR は 1 本（続きは追加 push。例外は前の PR が閉じた後と `gh-stack` の層）、大きさは 500〜800 行が目安（層に分けるのは今の変更に依存する境目があるときだけ）。レビューの結果が返った後に指摘への対応以外の新しい作業を足したら、その push でもう一度レビューを頼む

## [0.2.0] - 2026-10-10

### Added
- `dev-flow` スキルと `dev-flow-gate` フックを review プラグインから移した。issue-ops と同じプラグインで、依頼から `## 結果` までの流れが揃う。dev-flow-gate の状態は新しい置き場（`${CLAUDE_PLUGIN_DATA}/dev-flow-gate/`）で取り直す

### Changed
- dev-flow：自動マージの判定は既定ブランチの `.claude/dev-flow.json` で行い、作業ブランチの値では決めない（有効にする PR 自身を自動マージしないため）。自動マージの実行の場所はリポ側の文書に定めがあればそれに従う

## [0.1.11] - 2026-10-10

### Changed
- session-wrap・weekly-orchestrator-base：pr-review-triage（review）・bash-guard（guards）が別のプラグインだと書き添え、guards が無くても push 前の確認が読めるようにした

## [0.1.10] - 2026-10-10

### Changed
- issue-ops・session-wrap・weekly-orchestrator-base・context-diet：本文から日付つきの決定・実例・実測と、作った環境に固有の名前（私的スキル名・サービス名・ファイル名）を外した。別セッションの起動は、特定のスキル名ではなく「別のセッションを待機状態で起動できるスキルや仕組み（環境にあれば）」と機能で書いた

## [0.1.9] - 2026-10-09

### Changed
- session-wrap・weekly-orchestrator-base・issue-writeback：レビュー待ちの参照先を、review プラグインで統合された `pr-review-triage` にした

## [0.1.8] - 2026-10-06

### Changed
- issue-ops：アーキレビュー・ゲートの判定と PR 本文の欄は review プラグインの `dev-flow` に移し、ここには issue 側の操作だけ残した。`## 結果` は「`Closes` を書く前」ではなく「`Closes` の PR をマージする前」に書く、に揃えた。PR の突き合わせと body の読み方をコネクタのツールで書いた

## [0.1.7] - 2026-10-06

### Removed
- `pr-review-wait`・`pr-rereview`・コマンド `review-and-fix` を review プラグインへ、`testcase-generator`・`testcase-lint` を testing プラグインへ、`codebase-doctor`・`remote-setup` を devtools プラグインへ移した。引き続き使うにはそれぞれのプラグインを入れる
- `openapi-to-skills` を削除した（使われていないため）

## [0.1.6] - 2026-10-06

### Fixed
- issue-writeback：PR への読み取り（`gh issue view` に PR 番号を渡した場合など）を issue の書き戻し対象から外す。番号なしやブランチ指定の `gh pr` 書き込みも、出力か `gh pr view` で PR を特定して追跡する

## [0.1.5] - 2026-10-06

### Added
- プラグインの README

### Changed
- plugin.json に `homepage`・`repository`・`keywords` を追加

## [0.1.4] - 2026-10-06

### Changed
- pr-review-wait：bot のレート制限・上限の合図を「未レビュー」として扱い、明けるのを待って頼み直す。上限のコメントしか出していない bot も待つ対象に入れ、summarize 以外のコメントで来た合図も状態行に出す
- pr-rereview：レート制限が明けた bot への頼み直しは、再レビュー基準に関係なくその bot にだけ投げてよい

## [0.1.3] - 2026-10-06

### Security
- openapi-to-skills：生成する auth スクリプトと SKILL.md に spec の値をそのまま埋め込まないようにした（frontmatter も引用する）
- openapi-to-skills：認証まわりの URL は https に限る（http は localhost・127.0.0.1 だけ）。文字列でない・欠けた・空の tokenUrl は拒否し、discovery の token_endpoint も https に限る

## [0.1.2] - 2026-10-04

- 公開リポでの初版（スキル 10 本・フック 6 本・コマンド `review-and-fix`）
