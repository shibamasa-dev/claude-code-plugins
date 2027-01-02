---
name: codebase-doctor
description: Use when auditing a codebase for essential application features, when setting up a newly created repository (in an empty one it asks the purpose, proposes a stack and records the decision in CLAUDE.md), when onboarding to an existing codebase, when quality issues arise in vibe-coded projects, or when reviewing project setup at a phase boundary. Checks both implementation quality and agent working environment (CLAUDE.md, permissions, project-scoped skills, hooks). Idempotent — safe to run repeatedly. Triggers on "/codebase-doctor", "check codebase quality", "audit this codebase", "what's missing in this project", 「プロジェクト設定を見直して」「テストフェーズに入るので設定を見直したい」「リポジトリを作ったので初期設定して」「このプロジェクトに必要なスキルを入れたい」.
last_reviewed: 2026-12-17
review_after: 2027-06-17
---

# Codebase Doctor

Language-agnostic codebase audit. Detect project stack, check essential application features, report findings, and propose fixes with mandatory user review. In an empty repository it first asks a few questions, proposes a stack with a reason per tool, and records the agreed setup in a small marked section of CLAUDE.md.

## Workflow

```dot
digraph doctor {
  rankdir=TB;
  detect [label="1. Detect Stack" shape=box];
  start [label="1a. Project start: ask, propose, record" shape=box];
  select [label="2. Select Checks" shape=box];
  run [label="3. Run Checks" shape=box];
  report [label="4. Report" shape=box];
  propose [label="5. Propose Fixes" shape=box];
  review [label="6. User Review" shape=doublecircle];

  detect -> select -> run -> report -> propose -> review;
  detect -> start [label="only docs tracked"];
  start -> select;
}
```

### Step 1: Detect Stack, Guidelines & Phase

**Project root.** Every step works on one project root; "the repository", "the root" and paths such as `.claude/architecture.json` mean that folder. It is the repo root, unless the user names a project folder. When the user names none and the repo holds several projects of its own (manifests at depth 1–2 that no workspace definition at the root lists), ask which project to audit; a run that cannot ask audits the repo root and says in the report that the repo holds several projects. These stay at the repo root: `.context/` and `.git/info/exclude` (Step 4), CI config, and `.claude/verification.json` (the workflow plugin reads its `prChecks` only there). A project's CI is the workflows that run something in its folder (a working directory in it, or a command that names it); a path filter alone only decides when a workflow starts, so it does not count. The others belong to other projects.

**1a. Detect stack** from manifest files (the Detection table in `references/check-patterns.md`):
- Language(s) and framework(s) (package.json, go.mod, Cargo.toml, pyproject.toml, etc.)
- Project type: CLI, web API, library, desktop app, etc.
- Components: database, external APIs, message queues, etc.

Use Glob and Read on manifest files. Detect the stack from these files instead of asking the user. **Two exceptions**: which project, when the repo holds several (Project root above), and project start (1a-start).

Look for manifests anywhere under the project root (a monorepo's `apps/web/package.json` or `packages/api/go.mod` counts), ignoring `node_modules/`, `.git/`, `vendor/` and build output (`dist/`, `build/`, `target/`). Then pick the mode from the project root's tracked files (`git ls-files` run in that folder lists only its files):

| Repo state | Mode |
|---|---|
| CLAUDE.md has broken `codebase-doctor:decided-setup` markers (an opening marker without a closing one, or more than one section) | Not project start. Edit nothing, report `[WARN]` under Check 1, ask the user to fix the markers. Take the stack from manifests or inference if the repo has anything to infer from; otherwise report `Stack: undetermined (Decided setup markers are broken)` |
| A manifest exists | Normal audit |
| No manifest, but something other than docs and repo metadata is tracked (rule in `references/check-patterns.md`, "Detection: Project start") — a script, a Makefile, a Dockerfile, `*.tf`, YAML/TOML config, a non-empty dotfile (zero-byte files and `.gitkeep` placeholders do not count) | Not project start. Ask nothing. A Decided setup section, if present, is the stack; inference from file names and extensions fills only the areas it has no line for, marked `[inferred]` |
| Only docs and repo metadata, and CLAUDE.md has a Decided setup section | Not project start again. Use the section as the stack and ask nothing |
| Only docs and repo metadata, no Decided setup section | **Project start** — run 1a-start |

**1a-start. Project start: ask, propose, record.**

**Can this run ask?** Only an interactive session can. When the skill runs as a subagent, headless, or without `AskUserQuestion` and with no user turn to follow, it does not ask and does not wait: it writes no Decided setup section (CLAUDE.md is not created or changed), reports `Stack: none yet (project start)` with one line saying the project-start questions were skipped because the run cannot ask, and continues the audit, including the Step 4 report. In an interactive session without `AskUserQuestion`, ask the same questions — and later the Adopt question — in plain-text messages and wait for each answer.

1. **Ask only what the user's request does not already answer** ("make a CLI in Go" fixes the type and the language, so those questions are skipped). Use one `AskUserQuestion` call with at most these four questions; "Other" gives free text:

   | # | Question | Options | What it changes |
   |---|---|---|---|
   | 1 | What is this project? (the answer, plus any text typed under Other, becomes the Purpose line) | Web app with a UI / HTTP API or backend service / CLI or script / Library | Whether a framework, a UI test runner and a deploy target are needed |
   | 2 | Where will it run? | Serverless or edge platform / Container or VM / The user's own machine / Not decided yet | Language and runtime limits, whether there is a Hosting line |
   | 3 | Who works on it? | Just me / A small team / A team with required CI gates | CI strictness (lint and test only, or also typecheck and branch protection) |
   | 4 | Any language or tool you must use or avoid? | No constraints / Yes (type it under Other) | Hard constraints override every default |

   If the user declines or does not answer, write nothing, say so in the report, and continue the audit with `Stack: none yet (project start)`.

2. **Propose a stack** as a table in chat, one row per area, each with one reason tied to an answer above:

   | Area | Choice | Reason |
   |---|---|---|
   | Language / runtime | | |
   | Package manager | | |
   | Framework (omit when the project type needs none) | | |
   | Test runner (watch mode off) | | |
   | Lint / format | | |
   | CI | | |
   | Hosting (omit when question 2 was "The user's own machine" or "Not decided yet") | | |

   Choose in this order: a hard constraint from question 4; then the default the hosting platform documents first; then a language the user or the repo's docs already name; then the ecosystem's common default for the project type, saying in its reason that it is a default the user can change in "Change some rows". One tool per job, preferring a combined linter and formatter where the ecosystem has one. Fewest moving parts for "Just me". No version numbers — the manifest will carry them.

3. **Ask once more** with `AskUserQuestion` (or in plain text, as above): Adopt / Change some rows (Other: which) / Don't record. Only "Adopt" (after any changes) writes the Decided setup section. Installing the tools is not part of this step: they come later as Check 16 fixes through Steps 5 and 6.

4. Continue the audit with phase `setup`, using the section as the stack.

**The Decided setup section** — its template, where it goes, how later runs shrink it, and what happens to edits inside it — is defined in `references/decided-setup.md`. Read it before writing the section and on every run where CLAUDE.md has one.

**1b. Read AI agent guidelines** (AGENTS.md, CLAUDE.md, or equivalent) if present: the project root's, and the repo root's when that is a different folder. A Decided setup section counts as the stack while no manifest states it. This provides project-specific conventions (tech stack, commands, logging rules, coding standards) that inform all subsequent checks. For example, if AGENTS.md specifies "use slog for logging", the Logging check should verify slog usage specifically — not just any logging library.

**1c. Determine the phase.** The phase decides which checks get weight. Take an explicit statement from the user over inference ("we're entering the test phase" → `test`); a phase stated in a CLAUDE.md applies to the project whose root holds that file. With no statement, infer from the project root alone: its history is `git log -- <project root>`, and its tests, manifests and deploy config are the ones under it, its CI as in Project root above:

| Phase | Signals | Weighted checks | Layers |
|-------|---------|-----------------|--------|
| `setup` | few commits, no tests, no CI, no CLAUDE.md, or no manifest yet | 1, 12, 13, 16 — guidelines, permissions, stack-matched skills, toolchain | 6 |
| `design` | an application repo past `setup` (guidelines, manifest and CI in place) with little application source yet, or the user says the design is starting | 1, 6, 13, 16, 18 — guidelines, test policy, design skills, toolchain, architecture | 1, 2, 4 |
| `build` | source growing, tests thin or absent, no deploy config | 2-5, 13, 14, 16, 17, 18 — implementation basics, skills, automation, toolchain, real-app verification, architecture drift | 2, 3 |
| `test` | tests exist or user says testing is starting; CI config present | 6, 6b, 9, 10, 12, 13, 16, 17, 17b — testing, test-design knowledge, validation, test-command permissions, testing skills, CI wiring, real-app verification, trouble table | 3, 4, 6 |
| `release` | deploy config, tags/releases, production branch | 4, 11, 12, 15, 17b — config, security, permissions, remote execution, trouble table | 5 |

`design` exits when Check 18 passes; its done criteria are in `${CLAUDE_PLUGIN_ROOT}/references/design-criteria.md`.

Layers are the verification layers the phase needs at least, defined in `references/verification-layers.md`.

State the detected phase in the report. Checks outside the weighted set still run, but fixes for them are proposed at lower priority. In `setup`, rate checks 2–6 `[SKIP]` with the reason "phase `setup`; 6 is checked from `design` on, 2–5 from `build` on". In `design`, instead: rate checks 2–5 `[SKIP]` with the reason "prototype code; checked from `build` on", and report each other check outside the weighted set as one line with its rating and no fix proposal.

### Step 2: Select Applicable Checks

Based on detected stack, select from the check catalog below. Skip checks that don't apply (e.g., skip "Database Migrations" if no DB detected).

**Check execution order**: Run Check 1 (AI Agent Guidelines) first — its findings calibrate subsequent checks. Settle Check 6 (Testing) before finalizing any other rating, because a Testing `[FAIL]` adds the `[*]` suffix to every other check (see Check dependencies below). Other checks can run in any order.

**Idempotency**: this skill runs repeatedly over a project's life. Never propose what already exists. Read the current state first — installed skills, existing permission entries, existing hooks — and diff against what the phase needs. Report an already-satisfied item as `[PASS]` and propose nothing for it. Never overwrite a hand-written CLAUDE.md, permission list, or hook; propose additions only. One exception: in CLAUDE.md this skill writes and removes only the block it added — its `codebase-doctor:decided-setup` markers, what lies between them, and the one separating blank line it wrote — and never changes any other byte (see `references/decided-setup.md`).

### Step 3: Run Checks

For each selected check, search the codebase for evidence of implementation. Use Grep (rg-based, regex `|` for alternation) and Glob with language-appropriate patterns. See `references/check-patterns.md` for per-language search patterns.

If the detected language has no predefined patterns in `check-patterns.md`, infer patterns from the language's ecosystem (common libraries, idioms). Note `[inferred]` in the report for transparency.

**Check dependencies**: If Testing is `[FAIL]` (from `build` on: tests are missing or don't compile/run), add the `[*]` suffix to every other check's rating in both terminal output and report (e.g., `[PASS*]`). This signals that the check result could not be verified by tests. Add a footnote: `[*] Testing is FAIL — result not verified by tests.` This is important because static pattern matching alone cannot guarantee correctness.

Rate each check:

| Rating | Criteria |
|--------|----------|
| `[PASS]` | Library/pattern found AND used consistently across the codebase |
| `[WARN]` | Found but inconsistent (e.g., logging in some files, print in others) or config exists but no validation |
| `[FAIL]` | No evidence found, or anti-pattern detected (e.g., empty catch blocks) |
| `[SKIP]` | Not applicable to this project type, or held back in `design` (Step 1c) |

### Step 4: Report

Output both:
1. **Terminal**: Summary table with ratings
2. **File**: `.context/repo-setup/doctor/YYYYMMDDHHmmss_doctor_report.md` at the repo root (timestamp at generation time); for a project root in a subfolder, `.context/repo-setup/doctor/<project path>/YYYYMMDDHHmmss_doctor_report.md`. Later runs read it again, so it lives in the repo but stays out of git: before writing it, add `.context/` to `.git/info/exclude` (not to the tracked `.gitignore`) with
   ```bash
   f=$(git rev-parse --git-path info/exclude) && mkdir -p "$(dirname "$f")" && { grep -qxF '.context/' "$f" 2>/dev/null || { [ -s "$f" ] && [ -n "$(tail -c1 "$f")" ] && echo >> "$f"; echo '.context/' >> "$f"; }; }
   ```
   Outside a git repository, skip the exclude line and write the report all the same

Both carry the layer section (form in `references/verification-layers.md`).

Terminal format:
```
=== Codebase Doctor Report ===
Project: . (the repo root)
Stack: Go / CLI+Server / SQLite
Phase: test (user-stated)

[PASS] Logging .............. slog structured logging detected
[FAIL] Error Handling ....... errors swallowed in 3 locations
[WARN] Configuration ........ env vars used but no validation
[PASS] Graceful Shutdown .... signal.NotifyContext found
[SKIP] Input Validation ..... no external input boundary detected
[PASS] Testing .............. 42 test files, go test configured
[PASS] Dependency Lock ...... go.sum present and tracked in git
[FAIL] Database Migrations .. raw CREATE TABLE, no migration tool

Score: 4.5/7 (4 PASS, 1 WARN, 2 FAIL, 1 SKIP)
```

At project start with nothing recorded, write `Stack: none yet (project start)`.

Scoring: `PASS=1, WARN=0.5, FAIL=0, SKIP=excluded from total`. Score = sum / (total - skipped).

Report file structure (`.context/repo-setup/doctor/YYYYMMDDHHmmss_doctor_report.md`):
```markdown
# Codebase Doctor Report
**Date**: YYYY-MM-DD HH:mm:ss | **Project**: ... | **Stack**: ... | **Phase**: ... | **Score**: X/Y

## Summary
(terminal format table above)

## Detailed Findings
### [RATING] Check Name
**Finding**: what was found (with file paths and line numbers)
**Impact**: why it matters
(repeat per check)

## Fix Proposals
### [RATING] Check Name (Priority: High/Medium/Low)
**What**: brief description
**Where**: specific file(s) and location(s)
**How**: minimal code example
(repeat per FAIL/WARN)

## User Review
List of proposals for user to approve/reject.
```

### Step 5: Propose Fixes

For each `[FAIL]` and `[WARN]` item, propose a concrete fix (in `design`, only for the weighted checks; Step 1c):
- What to implement (brief description)
- Where to implement (specific files/locations)
- Example code snippet (language-appropriate, minimal)

### Step 6: User Review

Apply a fix only after the user approves it:
1. Present all proposals as a list
2. Ask the user which fixes to apply
3. Only implement approved fixes
4. After implementation, re-run the affected checks to verify

## Check Catalog

### Core Checks (always evaluate, in order)

#### 1. AI Agent Guidelines [L7]
- AGENTS.md, CLAUDE.md, or equivalent project guideline file exists
- Defines: tech stack, build/test commands, project structure
- Defines: coding conventions (logging, error handling, naming, etc.)
- **PASS**: guideline file exists with stack, commands, and conventions defined
- **WARN**: file exists but incomplete (e.g., stack listed but no conventions)
- **FAIL**: no guideline file found
- A CLAUDE.md holding only the Decided setup section rates `[WARN]`. Broken markers or a contradiction with the repo (see `references/decided-setup.md`) also rate `[WARN]`
- **Impact on subsequent checks**:
  - **PASS/WARN**: If guidelines define specific rules (e.g., "use slog"), subsequent checks validate against those rules — not just generic patterns. This tightens the audit.
  - **FAIL**: No project-specific rules available. Subsequent checks fall back to generic ecosystem patterns only. Note this in the report: "No project guidelines found — checks use generic patterns."
- **Fix**: on `[FAIL]`, propose running `/init` — it authors a CLAUDE.md from the codebase. On `[WARN]`, propose `claude-md-improver` to fill the gaps. Apart from its own Decided setup section, this skill does not write the file

#### 2. Logging [L5]
- Structured logging library in use (not just print/println)
- Log levels (debug/info/warn/error) available
- **Signals**: import of logging library, logger initialization

#### 3. Error Handling [L5]
- Consistent error handling pattern (not swallowed/ignored)
- Errors propagated or logged, not silently dropped
- **Signals**: empty catch blocks, `_ = err`, unchecked return values

#### 4. Configuration [L5]
- Externalized config (file, env vars, or flags — not hardcoded)
- No secrets/credentials committed in source
- **Signals**: config file loading, env var reads, .env in .gitignore

#### 5. Graceful Shutdown [L5]
- Signal handling (SIGINT/SIGTERM)
- Resource cleanup on exit (DB connections, file handles, goroutines)
- **Signals**: signal.Notify, process.on('SIGTERM'), atexit, shutdown hooks

#### 6. Testing [L3]
What this check asks grows with the phase: in `setup` it is `[SKIP]` (Step 1c), in `design` it asks only for the test policy, and from `build` on it asks for running tests and checks them against the policy.

- Test files exist
- Test runner configured (scripts, CI config, or Makefile)
- Reasonable coverage (not zero)
- **Signals**: test file patterns, test commands in scripts

**The test policy** is the project's own statement of how it tests, drafted from the design document before tests are written, so that tests come from the design's rules rather than from the code. It has three parts:

1. What each layer of tests covers (unit, integration through the real entry point, end to end), in this stack's words: its test runner, its entry points, its folders
2. The things that must never happen, taken from the design's must rules
3. That tests are written from those rules, not from the code

**Where the policy lives is not defined here**: it is in the same layout 6b reads (section 7 of the `testcase-generator` skill's `references/perspectives-common.md`, testing plugin). **Presence only for the file itself — never rate the quality of its content.** Without the testing plugin, report the policy parts as "not checked: the testing plugin, which defines where the test policy lives, is not installed", and rate the rest. If the layout names no test-policy file (an older testing plugin), report "test policy: not checked (the installed testing plugin does not define where the test policy lives; update it)" rather than "missing".

The policy is drafted from the design document, so it is asked for only where the project has one (a design map or design document, the one Check 18 reads) or already has a policy. Without either, report "test policy: not checked (no design document to draft it from)" and rate the rest of Check 6 as before.

From `build` on, when the policy exists, two more questions, both reported by path:

- **Test files that fit no layer.** Each test file added after the policy's first commit (`git log --diff-filter=A`) should fit one of the layers the policy describes; list each one that fits none. Test files older than the policy are not judged.
- **Entry points without a test.** Each entry point the architecture names (the design map or design document: the routes, commands or handlers a user or another system calls, such as where the representative flow starts) should have at least one test that drives it through that entry point, not only the functions behind it. List each one with none. When the architecture names no entry point, say "entry points: not checked (the architecture names none)".

Rating:

- **In `design`**: `[PASS]` the policy exists, `[WARN]` it does not, `[SKIP]` without the testing plugin, or without both a design document and a policy. No `[FAIL]` here: no policy yet is the normal state of the phase, not a broken suite, so it does not star the other checks
- **From `build` on**: `[FAIL]` no tests, no runner, or the tests don't run; `[WARN]` the tests run but the policy is missing where it is asked for, a test file fits no layer, or an entry point has no test; `[PASS]` everything that was checked holds (name what was not checked)
- **Fix**: for a missing policy, propose drafting it from the design document, with the three parts filled from this project: its layers in its own words, the things that must never happen written out one by one from the design's must rules (the reader judges the list by reading it, so not just their count), and the from-the-rules sentence, and hand the writing to `testcase-generator` (testing plugin); without the testing plugin, say the policy's location comes from it and how to install it. For an unfit test file, the user decides whether it moves into a layer or the policy gains one. For an entry point without a test, propose an integration test through it. The doctor writes neither the policy nor tests

**At the test milestone.** In `test`, Fix Proposals also carry two recommendations, whatever Check 6's rating, and they go through the same user review:

- **The rule-to-test check** (`rule-test-check`, testing plugin): whether the tests notice when a rule of the design is broken. Passing tests and coverage do not show that. Name its cost from that skill's "Cost, before a full run" section (read it, don't quote from memory), and that scoping to one module or to `must` rules cuts most of it. It needs a design document; without one, say it does not apply yet. When the testing plugin is not installed, say so plainly: "rule-to-test check: not available, the testing plugin is not installed (`/plugin install testing@shibamasa-plugins`)". Never recommend it as if it could run, and never count it as passed
- **The module map** (`module-map`, this plugin): test strength per file, refreshed after each merge. Name its cost from the measured table in the "Module map" section of `${CLAUDE_PLUGIN_ROOT}/README.md`. It reads TypeScript only and needs a design map; when either is missing, say which and that it does not apply yet

#### 6b. Test-design knowledge layer [L7]

Rated separately from 6 — a project can have a healthy test suite and still have none of
this, and vice versa. Do not fold this into the `6. Testing` rating.

The `testcase-generator` skill (testing plugin) carries the product-independent half of test design
(input/boundary/abnormal values, calculation first, Gherkin style, forbidden vague wording).
It reads a project-specific half on top of that when one exists. This check reports whether
that half is present. **Only presence — never judge the contents.**

| File | When it applies |
|---|---|
| `perspectives.md` | always — this product's own "what tends to break here" |
| `ui-terms.md` | only when the project has a UI — internal names ↔ on-screen labels |
| `playbook.md` | when tests exist, or the phase is `test` — the preconditions a run needs |

**Do not define the paths here.** `references/perspectives-common.md` of the `testcase-generator`
skill (testing plugin; section 7, "Project-specific perspectives") is the single source for where these live.
Read it and use what it says. A second copy of the layout here would drift from the first one.
If the testing plugin is not installed, rate this check **SKIP** (excluded from the score) and say
the testing plugin is missing.

**Which files apply**: `perspectives.md` always. `ui-terms.md` only when the project has a
UI — that is, the detected stack renders something a person operates in a browser or a
native window (a frontend framework, server-side templates, or static assets served to a
client). A backend-only API, a batch job, an ETL, a CLI, or a library has no UI.
`playbook.md` when tests exist or the phase is `test`.

Rate in this order — the four buckets are exhaustive, so every run lands in exactly one:

- **SKIP**: the phase is `setup` (there is nothing to design against yet), or the
  repository has no test target at all (docs-only, config-only), or the testing plugin is not
  installed (the layout cannot be read)
- **PASS**: every file that applies is present
- **WARN**: at least one applies and is present, but not all of them are
- **FAIL**: none of the files that apply are present

**Do not put the phase into the PASS/WARN/FAIL decision.** The phase decides *how loudly*
to report (Step 1c weights checks; Step 5 orders fixes), not whether the check holds.
- **Fix**: delegate to `testcase-generator` (testing plugin). **Do not write the files here** — see Boundaries.
  When proposing, say plainly that the templates ship empty on purpose: a perspective file
  whose content was guessed reads as finished while carrying nothing, which is the failure
  mode this whole layer exists to prevent. The contents come from someone who has watched
  this product break.

#### 7. Dependency Management [L6]
- Lock file present (go.sum, package-lock.json, Cargo.lock, poetry.lock, etc.)
- Lock file tracked in VCS (verify with `git ls-files <lockfile>`, not just .gitignore)
- **Signals**: lock file in project root, tracked in git
- Note: `requirements.txt` is a dependency declaration, NOT a lock file. Look for `poetry.lock`, `Pipfile.lock`, `uv.lock` for Python.
- No manifest at all — decide by where the stack came from:
  - from the Decided setup section: evaluate against that stack (a manifest is FAIL when its ecosystem uses one), not as `[inferred]`
  - inferred, and the ecosystem uses a manifest (Python, JS/TS, Go, Rust, …): `[FAIL]`, propose creating one
  - inferred, and the ecosystem has none (shell scripts, a Makefile, Terraform, a Dockerfile only, MkDocs, workflow-only, dotfiles, plain HTML): `[SKIP]` with that reason
  - no stack at all (a run that could not ask, broken markers in a docs-only repo): `[SKIP]` with that reason

### Conditional Checks (when component detected)

#### 8. Database Migrations (if DB detected) [L6]
- Schema changes managed by migration tool or versioned files
- Not raw CREATE TABLE in application code
- **Signals**: migration directory, migration library import

#### 9. Input Validation (if external input boundary detected) [L1]
- Validation at API endpoints, CLI args, or form handlers
- **Signals**: validation library, manual checks at handler entry points

#### 10. API Error Responses (if HTTP API detected) [L1]
- Consistent error response format (error struct/helper, not ad-hoc strings)
- Appropriate HTTP status codes (not everything 200 or 500)
- **Signals**: error response helpers, status code constants, error middleware

#### 11. Security Basics (if web-facing) [L5]
- CORS configuration
- Authentication/authorization middleware
- Parameterized queries (no string-concatenated SQL/commands)
- **Signals**: CORS middleware, auth middleware, prepared statements, parameterized queries
- **Scope**: this verifies the basics are *configured*. It is not a vulnerability hunt — when the project is security-sensitive or the basics are `[FAIL]`, hand off to the `security-review` skill for depth

### Project Configuration Checks (agent working environment)

These look at how well the project is set up **for agent work**, not at the application itself. All of them are diff-based: compare what the phase needs against what is already there.

#### 12. Agent Permissions [L6]
- `.claude/settings.json` exists and its `permissions.allow` covers the commands this phase actually runs (build, test, lint, package manager)
- No blanket wildcards that defeat the point of the prompt
- **Signals**: `.claude/settings.json`, `.claude/settings.local.json`; compare entries against the build/test commands found in Check 1 and the manifest
- **PASS**: routine commands for this phase run without a prompt
- **WARN**: settings exist but this phase's commands are missing (e.g. entering `test` with no test-runner entry)
- **FAIL**: no settings file, or every command prompts
- **Existing `deny` entries are deliberate restrictions**: never propose removing or overriding one. If the phase needs a command that a `deny` blocks, propose a narrower pattern-scoped `allow` and state what the `deny` is protecting against. Example: a project scaffolded from a template may deny whole-suite test runs on purpose (to stop an agent from looping on the full suite) while allowing pattern-scoped runs — entering `test` phase must not undo that
- **Fix**: delegate to the `update-config` skill. For entries derived from actual usage, `fewer-permission-prompts` reads the transcripts

#### 13. Project-scoped Skills [L7]
- The stack and phase have matching skills in `<project>/.claude/skills/`
- **How to decide what is missing**:
  1. List what is installed — `ls <project>/.claude/skills/` and `<project>/skills-lock.json`
  2. Map the detected stack and phase to capabilities (Next.js → React optimization / UI review; Cloudflare Workers → Workers idioms; entering `design` → `/architect` and `/statechart`; entering `test` → browser and E2E testing; entering `release` → deploy and threat modeling). `/architect` and `/statechart` usually live in user scope, so look in `~/.claude/skills/` too before proposing them
  3. Look those capabilities up in the user's skill catalog, if they keep one (an index of skill stores by what they give you)
  4. **Only if the catalog has no store for it (or there is no catalog)**, search with `find-skills` / `npx skills find <keyword>` — and add any newly found store to the catalog if one exists
- **PASS**: the capabilities this phase needs are installed
- **WARN**: partially covered, or a store exists in the catalog but nothing is installed from it
- **FAIL**: nothing installed for a stack with obvious coverage
- **Fix**: `npx skills add <store> --skill <name> -a claude-code -y` (no `-g` — this is project scope). Never install without user approval

#### 14. Hooks & Automation [L6]
- Repeated manual steps, or operations that must be blocked, are wired into `.claude/hooks/`
- **Signals**: `.claude/hooks/`, `hooks` in `settings.json`; look for steps the user has corrected more than once
- **PASS**: recurring corrections and forbidden operations are covered
- **WARN**: candidates exist but nothing is wired
- **SKIP**: no repeated pattern yet (normal in `setup`)
- **Fix**: delegate to the `hookify` skill

#### 15. Remote Execution Setup [L6]
- The repository can be brought up in a cloud environment (claude.ai/code, Cowork VM) when the work needs it
- **Signals**: the session-start scaffold under `.claude/`, `environment-setup.sh`
- **SKIP** unless the project is actually intended to run remotely — do not propose this by default

**When remote execution IS intended, two things need checking.**

**(a) Does the agent environment reach the cloud?** Cowork and cloud sessions do **not** read `~/.claude/skills/` (documented). Three routes get a skill there:

| Route | Reaches | Note |
|---|---|---|
| Enabled for the claude.ai account | Cowork **and** cloud | Synced at session start. Managed in Customize → Skills |
| Committed to the repo's `.claude/skills/` | Cloud only | Best for anything the team shares |
| Shipped in a plugin declared in the repo's `.claude/settings.json` | Cloud only | Plugins enabled only in user settings do **not** transfer |

Re-run Check 13 through this lens: for each skill this project depends on, confirm it is on one of these routes. If it is only in `~/.claude/skills/`, propose committing it to the repo (route 2), and mention route 1 for anything the user wants across all their cloud work. Same rule for user-level settings — a cloud session reads the repo's `.claude/settings.json` and org managed settings only.

**(b) Is an existing scaffold still sound?** When `setup.sh` / `steps.sh` / `environment-setup.sh` are present, verify — do not regenerate:

- The remote gate (`CLAUDE_CODE_REMOTE` / `CLAUDE_CODE_ENTRYPOINT=remote_*` / `REMOTE_SETUP_FORCE=1`) is intact. **A weakened or removed gate is `[FAIL]`** — it means the scaffold can fire locally
- `environment-setup.sh` is self-contained (no references to in-repo scripts — the repo does not exist yet at that layer)
- Every step ends `exit 0` (a non-zero exit fails session startup)
- The SessionStart hook has an explicit `timeout` (default is 60s)
- Provisioning stays within roughly 5 minutes, or the environment cache cannot be built

- **Fix**: delegate to the `remote-setup` skill — it owns generation and knows the two-layer split (environment vs session). This check only detects absence and breakage

#### 16. Toolchain [L2, L6]
Whether the project's lint / format / test / CI machinery is wired — not whether the code passes it (that is Checks 2-6).

- **Linter** configured for the detected language: `.eslintrc*` / `eslint.config.*`, `ruff.toml` or `[tool.ruff]` in `pyproject.toml`, `.golangci.yml`, `clippy.toml`, `biome.json` (linter and formatter in one)
- **Formatter** configured **and not fighting the linter** — a formatter with no linter-conflict rules disabled is a `[WARN]`, because the two will churn the same lines
- **Test runner wired to a command**, not merely test files present (`scripts.test`, `Makefile` target, `pyproject` entry)
- **Test runner watch mode off by default**, so an agent's run exits instead of waiting for file changes (e.g. Vitest `test: { watch: false }`, or a `test` script running `vitest run`). A runner that watches by default with no override is a `[WARN]`. Whole-suite runs are Check 12's concern, not this one
- **CI actually runs lint + typecheck + test** — read the steps in `.github/workflows/*.yml`, don't assume from the file's existence
- **Repo hygiene files**: `.gitignore`, `.gitattributes`, `.editorconfig`
- **PASS**: all applicable pieces wired and CI runs them
- **WARN**: pieces exist but disconnected (linter installed but no CI step; formatter and linter conflict)
- **FAIL**: none configured
- **Fix**: decide per area (linter, formatter, test runner, CI). Where the Decided setup section still has a line for the area, propose the tool it names and no other. Where it has none (never recorded, or removed once the repo stated it), propose the tool the repo's own files point to, else one matching the detected stack. Apply in this order: repo hygiene files, linter, formatter, test runner, CI. Merge into existing config files, never overwrite them, and install no package without approval

#### 17. Real-app verification path [L3]
Whether the project has its own skill that drives the real app the way users do (the same commands or screens, in order) and keeps evidence. Tests check functions; such a skill lets someone run the app end-to-end without touching production. **Only presence — never judge the contents** (same rule as 6b): `[PASS]` means the files exist, not that the skill isolates the run, keeps credentials out, has a read-only Doctor, observes its evidence or cleans up safely.

- **Signals**: `.claude/skills/verify-*/SKILL.md`, and `features/README.md` next to it
- **SKIP**: the phase is `setup`, the repository has nothing a user runs (a library, docs-only, config-only), or the guideline file from Check 1 records that the project needs no verification skill
- **PASS**: a `verify-*` skill exists and has `features/README.md`
- **WARN**: a `verify-*` skill exists but has no `features/README.md`
- **FAIL**: no `verify-*` skill
- **Do not put the phase into the PASS/WARN/FAIL decision.** As with 6b, the phase only sets how loudly to report
- **Fix**: propose running the `verification-skill-builder` skill (this plugin). It first decides whether the project is big enough to need one, so a small CLI may end with "not needed" — report that outcome as is. This check does not write the skill itself

#### 17b. Trouble table [L5]
Whether the project keeps a table of the troubles it expects: for each, how it is noticed, which log narrows the cause, and the date it was last caused on purpose and the log was seen to point to the cause. It answers "could we tell why it went down?" before a release. **Only presence — never read the contents** (same rule as 6b and 17): an empty table, one with no dates or one in an odd shape passes.

- **Location**: not defined here. `verification-skill-builder` (this plugin) owns where the table lives and its template, in its `references/trouble-table.md`; read it and use what it says
- **SKIP**: the phase is not `test` or `release`, or the repository has nothing that runs (a library, docs-only, config-only)
- **PASS**: the table file exists at that location
- **FAIL**: it does not; the finding names the path where it goes
- **Fix**: propose running `verification-skill-builder`, which creates the table from its template and gives the project's verification skill a step per row that causes the trouble and checks the log. The doctor writes no table and suggests no rows

#### 18. Architecture [L1]
Whether an application repo's design holds: in `design`, that its pieces exist; from `build` on, that the code has not drifted from them. What holds, the rating and the finding form are in `references/architecture-check.md`; read it before rating.

- **Locations**: in `design`, and in later phases when `.claude/architecture.json` exists, run `python3 '${CLAUDE_PLUGIN_ROOT}/skills/codebase-doctor/scripts/architecture_json.py' --root <project root>`. Report what it changed and whether the copied check script is older than the template. In a later phase without the file, run the same command with `--dry-run` (it writes nothing): when its output has a `map`, the finding is the missing file and its fix is the command itself, paths filled in and without `--dry-run`; with no `map`, propose no command and report the missing map under design step `structure`
- **Map against rules**: where the map and a dependency-cruiser config both exist, run `python3 '${CLAUDE_PLUGIN_ROOT}/skills/codebase-doctor/scripts/boundaries.py' --root <folder of the config> --map <map>` and report each line it prints (what the kinds mean is in `references/architecture-check.md`). It runs the project's own dependency-cruiser on its config, so in a repository you do not trust, ask the user before running it. Without dependency-cruiser, say "map against rules: not checked (no dependency-cruiser config)"
- **SKIP** only when the phase is `setup` or the repo is not an application (docs, config, a plugin or skill collection). A later-phase app with no `.claude/architecture.json` is rated, not skipped
- **Fix**: each finding names the design-flow step that fixes it; the check script comes from `${CLAUDE_PLUGIN_ROOT}/templates/check-architecture.py`

## Boundaries with other skills

This skill **audits and proposes; it does not build**. Besides its report and the `.context/` exclude line (Step 4), it writes two things on its own initiative: the Decided setup section, only after the user adopts the proposal, and `.claude/architecture.json` (Check 18: created in `design`, kept current later only where it exists), which records where files are and no decision, so a run that cannot ask writes it too. When a fix needs building, hand it to the skill that owns it. Run this one first when the question is "what is missing", then delegate each fix.

| To actually do this | Use | Why not this skill |
|---|---|---|
| Author a CLAUDE.md from scratch | `/init` | Check 1 detects its absence; this skill writes only its own Decided setup section |
| Keep always-loaded CLAUDE.md small | `context-diet` (workflow plugin) | this skill writes only a 13–15 line section and shrinks it; it does not trim other content |
| Rewrite or improve an existing CLAUDE.md | `claude-md-improver` | same — detection only |
| Add or relocate permission entries | `update-config` | Check 12 reports the gap; that skill edits settings.json |
| Derive an allowlist from real usage | `fewer-permission-prompts` | it reads transcripts, which this skill does not |
| Wire a hook | `hookify` | Check 14 spots the candidate only |
| Scaffold the project's test-design knowledge layer | `testcase-generator` | Check 6b detects absence only; that skill owns the layout |
| Decide where a Python venv goes, or clean up old venvs | `python-venv` (this plugin) | this skill checks the lock file only, not where venvs live |
| Decide when a full test run is due | `full-test-gate` hook (testing plugin) | Check 12 keeps the whole-suite deny; that hook decides timing |
| Enforce where docs and scripts live | `repo-structure-guard` hook (guards plugin) | this skill does not check layout |
| Set up a cloud execution environment | `remote-setup` | Check 15 is SKIP by default |
| Build a project's real-app verification skill | `verification-skill-builder` | Check 17 detects absence only |
| Create the trouble table and cause each trouble in a verification run | `verification-skill-builder` | Check 17b detects absence only; that skill owns the location and the template |
| Write the project's test policy | `testcase-generator` (testing plugin) | Check 6 detects absence and proposes the three parts; that skill owns the location |
| Check whether the tests notice a broken design rule | `rule-test-check` (testing plugin) | Check 6 recommends it at the test milestone |
| Produce the design (map, ledger, contracts, decision issues) | `design-flow` (this plugin) | Check 18 finds the unmet step and names it |
| Write dependency rules | the stack's dependency linter config | Check 18 checks that the linter runs in CI (or the pre-PR checks) and, for dependency-cruiser, where its rules and the map disagree; it changes neither |
| Hunt for vulnerabilities | `security-review` | Check 11 only verifies the basics are configured |
| Review a diff or a PR | `code-review` | this skill audits the whole project, not a change |
| Find and install a skill by capability | the user's skill catalog (if any) → `find-skills` | Check 13 uses that route; it is not a search tool itself |

## Adding Custom Checks

Users can request additional checks during the session. When asked, add them to the audit dynamically. Common additions:
- Internationalization (i18n)
- Accessibility (a11y)
- Performance monitoring
- Rate limiting
- API versioning
