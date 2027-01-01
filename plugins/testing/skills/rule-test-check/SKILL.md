---
name: rule-test-check
description: Checks whether the tests notice when a rule from the design document is broken. A subagent that sees only the design writes the rules (must / should / minor, quote, line); matchers find the code and tests, break each must rule in a temp copy one at a time, confirm with a probe that behavior changed, and report per rule caught (or caught with an untested entry point) / partly / missed / no test / static / by review / outside / code differs / rule wrong, the missing test, sentences that read two ways, time and tokens. Never changes the user's files. Use it when asked "do the tests protect the design?", "which rules are untested?", "is our coverage real?", "mutation test against the spec", or in Japanese 「テストが設計を守っているか確かめて」「設計書のルールがテストされているか」「テストの穴を探して」「壊しても落ちないテストを探して」「カバレッジは高いのに不安」. Writing the missing tests is testcase-generator's job.
last_reviewed: 2026-12-18
review_after: 2027-06-15
---

# rule-test-check

Coverage and test counts say tests exist. They don't say a test fails when a rule the design depends on is broken. This skill answers that per rule: it breaks the rule in a copy of the repository and watches whether a test notices.

In the trial this skill comes from (a 947-line design, 190 passing tests), only 18 of 71 must rules were caught when broken. No code contradicted the design; the gaps were all in the tests.

## What it needs

- **The design document**: the source of truth for what must hold. A spec, an architecture document, a README section. Not the code.
- **Installed dependencies.** The copy takes `node_modules` or `.venv` from the repository, so install there first. `start` stops before copying anything when `package.json` declares dependencies and there is no `node_modules`, or `uv.lock` has no `.venv` (or no folder at `UV_PROJECT_ENVIRONMENT`), and prints the command to run (`npm ci`, `pnpm install --frozen-lockfile`, `uv sync`, ...). Installing changes the repository's dependency directory, so ask the user unless they already said to. Don't prepend the install to the test command: it would run again for every breakage.
- **The test command**, run from the repository root (`npm test`, `pytest -q`, `go test ./...`). It must pass twice in a row before anything is broken, or a breakage can't be told apart from a flaky failure. If one test is flaky or already failing, exclude it in the command and say so in the report.
- **The check command**, if the repository has one that is not part of the tests (type check, dependency rules, lint). With it, a breakage the compiler catches is `static`, not `missed`.
- **Scope and severities**. By default the whole repository and only `must` rules get breakages. Narrow to one module or widen to `should` when the user asks.

Ask for what you can't find. Read `package.json`, `pyproject.toml`, `Makefile` or the CI workflow for the commands before asking.

## Cost, before a full run

`start` prints an estimate from the design's length and the measured test time. Tell the user before going further, unless they already asked for this scope. For scale, the trial cost about 860k tokens and 80 minutes of waiting: 210k tokens and 7 minutes to extract 230 rules from 947 lines, then two matchers at 300-350k tokens and 38-74 minutes each for about 370 breakages. Scoping to one module or to `must` cuts most of it.

## Steps

The script is `${CLAUDE_PLUGIN_ROOT}/skills/rule-test-check/scripts/rtc.py` (call it RTC below; in a command, put its path in single quotes) and the verdict definitions are `${CLAUDE_PLUGIN_ROOT}/skills/rule-test-check/references/verdicts.md`. Read the verdicts before judging anything.

1. **Start.** It copies the repository to a temp directory, records checksums, writes the numbered design for the extractor and runs the baseline:

   ```bash
   python3 RTC start --repo <repo> --design <design.md> --test-cmd "<test command>" [--check-cmd "<check>"] [--run-id <id>]
   ```

   Both commands run from the copy's root, so write paths relative to the repository; a command that names the repository's own path would run the original, and `start` refuses it. Variables that point into the repository (an activated venv's `PATH`, `VIRTUAL_ENV`, `PYTHONPATH`) are pointed at the copy for every command.

   It prints the run directory (`<repo>/.context/testing/rule-test-check/<run-id>/`, the run id defaults to the time) and the estimate, and records the commit checked out. Dependency directories (`node_modules`, `.venv`, `venv`) are copied as well, with links and editable-install paths that pointed into the repository pointed at the copy, so the tests in the copy load the copy's code; on a large `node_modules` the copy takes a while. A red baseline stops here.

2. **Extract.** Dispatch the `testing:rule-extractor` agent with just the path `<run>/design.txt`. It writes `<run>/rules.json`. Don't give it the code, the tests or a summary of them, even to help: rules read through the code inherit the code's mistakes, and that blindness is what lets the report find where code and design part. The agent's tools are only Read and Write, and the plugin's `rule-extractor-guard` hook refuses any file but `design.txt` and `rules.json` of a run.

3. **Pick the rules to break**: those of the requested severities. A scope chooses rules by where their code lives, and the matchers decide that once they have found the code, so hand them all the rules of those severities with the scope. A rule in scope is still broken wherever it can be lost, including an entry point outside the scope.

4. **Match and break.** Dispatch `testing:rule-matcher` with: the run directory, the path of RTC and of `verdicts.md`, its rule ids, the scope, and its verdict file name (`verdicts-1.json`). One matcher is enough for a few dozen rules. For more, split the ids between two and run them at the same time: they share the copy, and RTC's lock runs their breakages one at a time, because parallel test runs made slow tests time out and count as caught in the trial.

5. **Finish.** A subagent can't see its own token use; the figure is in each subagent's completion notice (the task notification or the Agent tool result you got back), not in its reply. Add those up for the extractor and every matcher, then:

   ```bash
   python3 RTC finish --run <run> --tokens <sum> --verdicts <run>/verdicts-*.json
   ```

   It removes the copy, compares the repository's checksums with those taken at start, refuses verdicts the recorded breakages don't back, and writes `<run>/report.md` and `<run>/verdicts.tsv`. Working time runs from `start` to the last file the agents wrote, so a wait before `finish` shows only in the elapsed time; a wait before the extractor is dispatched (the user's answer to the estimate) still counts as extraction, and a verdict file rewritten after a refused `finish` moves the end. When another process moved the checkout during the run (a `git pull`), files the new commits changed are listed apart from edits, with the commits; only edits make `finish` fail. If it refuses a verdict, the message says which and why; ask the matcher to correct it, or start a new run for more breakages.

6. **Report to the user**: the summary table, the must rules that are not `caught` (including `caught, entry untested`) with their missing test, the causes that repeat, the failures the matchers did not count and why, the ambiguous sentences, working and elapsed time, tokens, and the checksum line. The extractor's doubts (a `breaks_if` that looks inverted, a severity that looks too low) are the user's to decide: list each with what changes if they agree, such as a should rule that would become must and get breakages in a new run. Point to `report.md` for the rest.

## What the report is for

Each row says which test is missing, written from the rule, so the user (or `testcase-generator`) can write it without reading the code first. Causes that repeat matter more than single rows: "every route is untested" is one fix, not twenty. A `code differs` row is a question for a person, not a bug report: the design or the code may be the one to change.

Writing tests or changing code is not this skill's job.

## Safety

- Breakages run only in the temp copy. The user's files are never edited; `finish` proves it with checksums of every file outside `.git`, `.context` and the dependency directories. If a run is killed, nothing in the repository changed; the next `break` or `finish` stops the test run it left behind, restores the copy from its journal, and `finish` still compares checksums.
- The skill itself sends nothing off the machine: no uploads, no artifacts. The tests, the check command and the probes run as they are, so whatever network access they make (an integration test that calls an API) still happens; leave such tests out of the test command if that matters. The report stays in `.context/`, which `start` adds to `.git/info/exclude`.

## Where files go

| What | Where |
|---|---|
| Report, verdicts, rules, breakage log | `<repo>/.context/testing/rule-test-check/<run-id>/` (not committed) |
| The temp copy | the system temp directory, removed by `finish` |
