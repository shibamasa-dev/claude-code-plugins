---
name: verification-skill-builder
description: Builds a project's own real-app verification skill (`.claude/skills/verify-<app>/`) that drives the app the way its users do — a launch that isolates the run, a doctor that says whether it is safe to drive, commands run in the order of a script, evidence that is observed rather than trusted, and a cleanup that stops only what it started — plus a feature map of action → command → observed result, and a step per row of the project's trouble table that causes the trouble and checks that the log tells the cause. Use when codebase-doctor reports no real-app verification path, or for "make a verification skill for this repo", "prove this CLI works end to end", "script how to run the real app", or in Japanese 「検証スキルを作って」「verify スキルを作って」「実アプリで動作確認する手順をスキルにしたい」「台本どおりに CLI を叩いて確かめたい」.
last_reviewed: 2026-12-17
review_after: 2027-06-17
---

# verification-skill-builder — build a project's own real-app verification skill

Unit tests show that functions behave. They don't show that the app works when a user runs its commands one after another, with real state in between. This skill writes a project-local skill that does that: it starts an isolated copy of the app, drives it through a script, and leaves evidence behind.

Its reader is another agent, busy with some other task, meeting this app for the first time. Write every step so it can be followed cold: real commands, real paths, no placeholders.

## 0. Decide whether the project needs one

The result is a few helper scripts and a feature map, often several hundred lines. Build it only where that weight pays off:

- **Build**: an app with several user-facing commands or screens whose correct behavior depends on running them in order (a scheduled job made of steps, a CLI that keeps state between runs, a service with multi-step flows).
- **Don't build**: a library, a single-command tool, or an app whose unit and integration tests already run the user's path end to end. Say so in one line, offer to record that decision in one line of the project's CLAUDE.md (codebase-doctor then stops proposing it), set up the trouble table (step 3b) if the app runs somewhere it can fail, and stop.

## 1. Read the repo before asking the user

Work these out from the code, README and existing scripts. Ask the user only what the repo cannot tell you.

- **Surface**: what do users touch — CLI, web UI, API, desktop app? Pick the main one; list the others.
- **Start**: the repo's own command for running it locally, with the env vars, ports, data directories and seed data it needs.
- **Drive**: an existing harness first (end-to-end specs, scripts the repo already uses), then a generic one (plain shell for a CLI, HTTP for a service, a browser driver for a UI).
- **Observe**: exit codes, output, files written, database rows, logs.
- **Isolate**: can state, output and config be pointed at a throwaway directory? Which commands reach production services, spend money, send messages or need someone's credentials?

If the checkout does not run as it is, fix only what belongs to the verification setup (its environment, dependencies, or the run's own config). Do not change the app's code: report the failure with its exact output and stop building. Steps recorded against a checkout that doesn't start are wrong from the first line.

## 2. Write `.claude/skills/verify-<app>/SKILL.md`

Frontmatter gives the skill its `name` (`verify-<app>`) and a `description` saying which app and surface it covers and when to use it; a skill without frontmatter is never loaded. The body has these parts, each built from what step 1 found.

**Launch** — one command that creates an isolated run:

- A fresh run directory per run. State, databases and output paths point into it.
- Tokens for production services are unset. External commands that send, spend, open things or read secrets (messaging CLIs, password managers, OS "open" helpers) are replaced by stand-ins on `PATH` that only log their arguments.
- A server is started from an empty data directory and waited on until it is usable, not just until the process answers. For a short-lived CLI there is nothing to keep running: launch only prepares the environment, and the readiness check moves into Doctor.
- If launch fails partway, it removes what it created.

**Doctor** — one read-only command that answers "is it safe and worth driving this run?" and exits non-zero when not:

- Every state and output path is inside the run directory and differs from the production locations.
- Production tokens are absent; each stand-in comes first on `PATH`.
- Required tools and versions are present; the app revision under test is recorded.

Run it before driving and whenever something looks off. Never drive a run that Doctor rejects.

**Drive** — the script: an ordered list of commands taken from this repo (real flags, real IDs, real file names). For every step, record what was typed, both output streams and the return code. For a UI, also keep a screenshot at each checked step. Prefer stable handles (subcommands, flags, routes, accessible names) over positions and timing.

**Evidence** — where proof goes (outside the run directory, ignored by git) and what counts as proof:

- Go in through the entry points users have; don't reach into internals or call hooks that exist only for tests.
- The action and the state it left, checked from a second view: query the database directly, list the output directory, read the log.
- **Don't trust a dry-run or test mode by its name.** Observe what it actually did: count network connections, external processes started, and files written and where (an audit hook, `strace`, `fs_usage`, or a wrapping shim). Some dry-runs still open connections or write state.
- **For a UI, a failure carries its trace**: the steps up to the one that failed, with what was on screen at each, and a screenshot at the checked step. "Timeout" alone is not evidence.
- A test that was skipped is not a pass. Report skips with their reason as unverified.

**Cleanup**:

- Stops only what this run started, using the process IDs or session names that Launch recorded. Never kill by name pattern (`pkill -f`, `killall`): the user's own sessions and other runs can match.
- Removes the run directory and keeps the evidence.
- Compares a fingerprint of the production state taken at launch with one taken now, and exits non-zero when it changed or could not be taken.

**Troubles** — one step per row of the trouble table (step 3b), each run inside the isolated run like any other step:

- Cause the trouble the row names, in the run directory or against a stand-in (a settings file with a typo, a stand-in service that refuses the key or never answers, an input that makes the code raise). Never cause it against a production service.
- Check that the log or output the row names points to the cause, and keep that log as evidence.
- When it does, write the date into the row's last column. When it does not (the log shows that something failed but not where or why), leave the column as it is (empty, or the date it was last traced) and report the row as not traced in this run: that is the finding the table exists for.
- A row that can only be caused in production or with someone's credentials (a real certificate expiring, a permission revoked on a real account) is listed under `unverified: needs <what>`, with its date column left as it is.
- With no rows yet, say "no trouble steps: the trouble table has no rows" in the run's result. That is not a pass.

**Helpers** — mark each bundled script runnable (`chmod +x`) and give its exact call in the skill body.

## 3. Start the feature map

Create `features/README.md` and one file per user-facing feature, three to five to start (from commands, routes, menus or docs). Use [references/feature-map-template.md](references/feature-map-template.md).

- The map is also the pass / fail rubric for a run: a feature passes when every `Driving it` line shows its recorded result and Gotchas lists no unverified journey for it. A feature with an unverified journey is reported as unverified, not as passed.
- Every feature file uses the same fixed headings in the same order. Write them in the language the project's docs use, pick them once, and keep them identical across files so a reader always knows where to look.
- `Driving it` pairs each user action with the exact command and the result a run actually showed. Write expected results from an observed run, not from reading the code, and check each one against the README, docs or spec where they cover it. When an observed result contradicts them, report the feature as failing instead of recording the wrong result as expected. Where no document covers a result, record what was observed and note `observed, no spec` under `Gotchas`. When a later run differs, either the app changed or the map was wrong; both are worth knowing.
- **Journeys that need someone's credentials or touch production external services** (real logins, sending messages, payments, writes to shared storage) are not driven. List them under `Gotchas` as `unverified: needs <what>`.
- Never weaken a journey to make it pass. A missing precondition is a failure, with the reason in `Gotchas`.

## 3b. The trouble table

The table lists the troubles the project expects: how each is noticed, which log narrows the cause, and when it was last caused and confirmed. Its location and template are in [references/trouble-table.md](references/trouble-table.md).

- If the table exists, read its rows and write one Troubles step per row (step 2). Don't add, remove or reword rows.
- If it does not, create it from the template, with the header row only. Don't fill in rows yourself, not even likely ones: a guessed row reads as a trouble someone expected and checked, and codebase-doctor passes the table once it exists. Rows come from people who expect or have seen the trouble. Tell the user the table was created empty and this reason, so they know the rows are theirs to add.
- Don't add logging to the app for a row. Logging is added only after a trouble was caused and could not be traced, and that is the project's change to make, not this skill's.

## 4. Prove it once before handing over

Follow the new skill's own steps end to end: Launch → Doctor → Drive one feature from the map and every Troubles step that can run → Evidence → Cleanup.

- After Cleanup, list the evidence directory. If cleanup removed the proof, this step fails.
- Run Cleanup after failed attempts too, so they don't leave processes or directories behind.
- List every stand-in that differs from the real environment (unset tokens, a local directory in place of mounted storage, synthetic input files). Those parts stay unverified until a run in the real environment covers them.

One successful run is not enough. Run the finished skill several times in a row (three is a reasonable start), and record the duration and the pass or fail result of each run. A run that passes only sometimes is a defect of the skill (a race, leftover state, a timing guess): fix it before calling the skill done.

Until it has run cleanly several times, the skill is unfinished.

## 5. Report

- Path of the new skill and its files
- The proof runs: how many, the duration and the pass or fail result of each run, and for one run its ID, each step's exit code, where the evidence is, and that it survived cleanup
- Stand-ins and journeys left unverified
- Per trouble-table row: traced (with the date written), not traced (what the log showed and what it lacked), or unverified (what it needs); or that the table has no rows yet and why it starts empty
- Bugs in the app found along the way, reported only (this skill does not change the app under test)

## 6. Keep it current

When a feature is removed or renamed, delete or rename its feature-map row and its verification step in the same change. A map that still lists a removed feature fails every run for the wrong reason. When a row of the trouble table is added, changed or removed, add, update or remove its Troubles step in the same change.

## Boundaries with other skills

| To do this | Use |
|---|---|
| Find out whether a repo has a verification skill at all | `codebase-doctor` (Check 17) |
| Find out whether a repo has a trouble table | `codebase-doctor` (Check 17b) |
| Design test cases and their perspectives | `testcase-generator` (testing plugin) |
| Launch the app once to look at a change | the app's own run command; this skill is for a repeatable, scripted proof |
