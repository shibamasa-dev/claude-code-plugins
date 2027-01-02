# Changelog

Change history of the repo-setup plugin (named devtools up to 0.2.2). Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are the `version` in plugin.json.

## [0.19.1] - 2027-01-02

### Changed
- codebase-doctor: verification layer 6 (feedback loop) is covered when CI runs the repo's checks on every change. Missing agent permissions, or an install that ignores the lock, no longer make the layer missing; they stay findings of their own checks (#191).

### Fixed
- codebase-doctor: the layer section says when a layer is covered and when it is missing, so runs that see the same facts give the same verdict. A layer is judged by what is wired; one only suspected to be broken stays covered, marked `not confirmed by a run`, and one the doctor ran and saw unable to run is missing. There is no partial state (#191).

## [0.19.0] - 2027-01-02

### Added
- codebase-doctor (Check 18): an app past `design` with a design map but no `.claude/architecture.json` gets the exact command that writes the file as a proposed fix. The doctor looks with `--dry-run` and still writes nothing there on its own; when the generator finds no map, the finding is design step `structure` instead (#186).

## [0.18.2] - 2027-01-02

### Fixed
- codebase-doctor: the commands for `architecture_json.py` and `boundaries.py` quote the script's path, so they run when the plugin's path has a space or a `$` in it, as it can when the Claude desktop app loads the plugin (#279).

## [0.18.1] - 2026-12-22

### Changed
- codebase-doctor: the section on boundaries says the skill also writes its report and the `.context/` exclude line, as Step 4 does.
- codebase-doctor: capitals and "(MANDATORY)" labels are gone from six rules; the rules themselves are unchanged.
- python-venv: states that no hook blocks `uv pip sync` on a shared venv, without the history of the removed guard.

## [0.18.0] - 2026-12-20

### Added
- design-flow: a design step `qualities`, right after `purpose`. Claude asks only what is still unclear about how the app is used (how many, how often, how much data, what a delay or failure costs), proposes the requirements that follow from that use, each with where Claude observes it (a test, a gate step, or a production metric and how it is read), and writes what the user accepts into a new Qualities section of the architecture map. "Nothing beyond the flow working", with its reason, is a complete answer for a small tool (#245).
- codebase-doctor: Check 18 judges the new criterion like the others, and from `build` on reports a measurement the Qualities section names that is missing or that the gate (or the place the section names) does not run. It reads the test files and the CI or job config only; it never runs a measurement, reads run history or queries production. A section that says nothing is needed is silent (#245).

### Changed
- Projects already past `design` get one new Check 18 finding, `design step qualities`, until their map has a Qualities section; one line ("nothing beyond the flow working", with the reason) clears it (#245).

## [0.17.0] - 2026-12-18

### Changed
- module-map: SKILL.md's commands show `--project <folder>` for a repository with several projects, with one worked example (settings file, `root`, where the design map has to be) (#242).
- module-map: a settings file from before the design map (`modules`, `planned`, `mayUse`) no longer stops `check`, `build` and `hash`; each key gets a note saying where it now goes (the design map's components or boundaries table, or the dependency rules), and the map ignores it (#242).
- codebase-doctor and module-map: a unit the rules draw inside another unit or inside a child is reported as a third level the map cannot name, with the two ways out (widen the rule to the unit or child that holds it, or move the inner unit up to be a child of its own). The rows to add put its files in the holding unit, so every file falls under exactly one proposed child; with those rows the build stops again until the rule or the code changes, since the design map stays the source. Before, both units got no row and their files were listed with no reason (#242).

## [0.16.0] - 2026-12-18

### Added
- design-flow and the `architecture.md` template: a component may have child components, one level down; a child's id is its path under its parent's (`core` -> `core/domain`). Boundaries are a table, one row per component with what it may use, so a script can read them; the template shows a parent with four children (#239).
- codebase-doctor (Check 18): `scripts/boundaries.py` compares the design map with dependency-cruiser's rules and prints each disagreement: units the rules tell apart that the map does not name (with the rows to add), a direction the map allows and a rule forbids, a direction the rules allow and the map does not state. It picks no side (#239).

### Changed
- module-map: draws a component's children as inner rings on its disc, with test strength per child and per component (files no test loads counted apart, types-only ones included). When the rules tell apart units the design map does not name, the build stops and prints the child rows and boundaries rows to add, through design-flow's step `structure`; it never draws units the map lacks. Two units in one folder get no row: their files are listed instead (#239).

## [0.15.0] - 2026-12-17

### Added
- codebase-doctor (Check 17b, trouble table): in `test` and `release`, reports whether the project has its trouble table, presence only and never its contents; the finding names where the table goes, read from verification-skill-builder. `[SKIP]` in other phases and in a repository with nothing that runs (#231).
- verification-skill-builder: owns the trouble table (`references/trouble-table.md`: `docs/operations/troubles.md` in the project root, with the columns expected trouble / how it is noticed / which log narrows the cause / last caused and confirmed). It creates the table with no rows and says why (a guessed row reads as checked), even when no verify skill is built. The verify skill it builds gets a step per row that causes the trouble in the isolated run, checks that the named log points to the cause, keeps it as evidence and writes the date; a row whose log does not point to the cause is reported as not traced, and one that needs production or credentials as unverified (#231).
- codebase-doctor (Check 6, at the test milestone): recommends the rule-to-test check (`rule-test-check`, testing plugin) and the module map, each with its cost read from that skill or README, and says plainly when the testing plugin is not installed or when the module map does not apply (not TypeScript, no design map) (#229).
- `tests/test-trouble-table.sh`: the trouble table's template has no rows, its location and the test policy's location each live in one file, and 17b is weighted in `test` and `release`.

### Changed
- codebase-doctor (Check 6, Testing) grows with the phase: in `setup` checks 2–6 are `[SKIP]` with a reason, so Testing no longer fails in an empty repository and stars every other check; in `design` it asks for a test policy drafted from the design document (what each layer of tests covers, what must never happen, tests written from the rules) and proposes one, rated `[WARN]` when absent; from `build` on, when the policy exists, it also lists test files added after the policy that fit none of its layers and entry points the architecture names that no test drives. The policy is asked for only where a design document exists. The policy's location comes from testcase-generator's layout; without the testing plugin that part is reported as not checked (#229).

## [0.14.0] - 2026-12-17

### Added
- module-map: a skill that builds a 3D map of a TypeScript repository as a private Artifact and refreshes it after a merge. Its discs are the components of the design map (found as codebase-doctor finds it; a component's id is its path, and one with no source file yet is drawn as planned), its red lines are what dependency-cruiser's config in the mapped folder forbids (the linter's own verdicts), and its colors are the share of deliberate breakages the tests notice, measured one at a time in a temporary copy of the default branch. Without a design map, or with components coarser than the units the dependency rules tell apart, it sends the user to design-flow's step `structure`. A small settings file (`module_map_settings`) holds only the test command, labels and the Artifact's URL. In a repository that holds several projects, each project has its own settings file, map and Artifact (`--project`), named `Module map: <repository> / <project>`.
- The plugin's first hooks (`hooks/refresh.py`): after a merge that touches what the published map was built from, ask once per merge commit to refresh it, and at session start say how many merges it is behind. They act only in a repository that has the settings file and whose map was published from this machine, and ask about a project's map only when a merge touched that project.
- module-map refuses a settings root outside its project and an external service named like a component, looks for the design map only in the project's folder, treats a run where every test is skipped as unmeasured, keeps imports that decorator metadata needs, and a settings file removed from the default branch switches the hooks off.
- module-map leaves out of the share a breakage that stops the test command with no failing test in the report (a type check, a signal), and shows how many per file; the hook does not ask after a merge that changes only files no test reads.
- module-map review fixes: test commands no longer see `GIT_DIR` and the like, a breakage cut by the time limit is put back before the page is drawn, a JUnit report whose root is a suite keeps its file, `x.helpers.ts` no longer takes `x.test.ts`'s tests from `x.ts`, a project's broken settings no longer stop the hook for the others, settings restored on the default branch switch the hook on again, and a design map declared above the project is not taken.
- `tests/test-module-map.sh`: the module map's unit tests on a small repository with a design map, dependency rules and node tests.

## [0.13.0] - 2026-12-14

### Added
- codebase-doctor: a project root. Every step works on one folder: the repo root, or a project folder the user names. A repo that holds several projects not listed in one workspace makes the doctor ask which one; a run that cannot ask audits the repo root and says so. The phase is inferred from that folder's own history (`git log -- <project root>`), tests, manifests and deploy config, and CI counts only where a workflow runs something in that folder (a path filter alone does not count). `.claude/architecture.json` is written in the project root; a subfolder project's reports go to `.context/repo-setup/doctor/<project path>/`.
- design-flow: works on the same project root, reads that project's reports, and runs its "Gather what exists" git commands in that root.
- `tests/test-project-root.sh`: a repo with a project in design beside one with tests, CI and a Dockerfile.

### Changed
- codebase-doctor: in `design`, checks 2–5 are SKIP ("prototype code; checked from `build` on") and other checks outside the weighted set are listed one line each with no fix proposal.
- design-flow: the default location of a new map is `docs/design/architecture.md` in the project root (an existing map stays where it is unless moved), so a layout rule against new files directly under `docs/` is not hit.
- codebase-doctor (Check 18): one root dependency-linter config applies to a workspace of one language; projects in different languages keep their own linter and config, each checked on its own. The copied check script goes under the project root (`<project>/scripts/architecture/` for a subfolder project, clear of a layout rule against scripts directly under `scripts/`) and the gate runs it with `--root <project root>`. `.claude/verification.json` stays at the repo root.

## [0.12.0] - 2026-12-14

### Added
- design-flow: a "Gather what exists" section run before the first step and when the design is picked up again. It looks for design material on branches that are not merged or not pushed, design documents under other names or places, and decisions already made in issue bodies and comments, then asks the user which is current.
- design-flow: where decisions go when no child issue can be made (the goal issue is itself a child): a decision table in the goal issue's body, kept current; comments hold only the discussion.

### Changed
- `references/design-criteria.md`: `purpose` needs a representative use case that says who does what, with a concrete input and result; success or acceptance criteria alone no longer meet it. design-flow asks the user for the use case when the goal issue has criteria but none.
- codebase-doctor: `scripts/architecture_json.py` finds a map whose level-2 headings start with the Japanese equivalents of Components and Boundaries (`コンポーネント`, `構成要素`; `境界`) as well as the English ones, so a map written in Japanese is no longer missed. It writes `.claude/architecture.json` as UTF-8, so a non-ASCII path stays readable instead of becoming `\u` escapes.
- `templates/check-architecture.py` (template version 2): reads the components table under the same Japanese headings, so a ledger checked against a Japanese map passes its `refs` check. The doctor reports existing copies as older and proposes replacing them.
- `tests/test-architecture-json.sh`: a Japanese-heading map in a non-ASCII folder, chained through the copied check script.

## [0.11.0] - 2026-12-10

### Added
- codebase-doctor: verification layers. `skills/codebase-doctor/references/verification-layers.md` defines seven layers by what they guarantee (shape, static analysis, example-based tests, exhaustive verification, runtime verification, feedback loop, judgment), when a layer counts as covered or missing, and the report section's form. The phase table gains a Layers column with the minimum per phase (`setup` 6, `design` 1, 2, 4, `build` 2, 3, `test` 3, 4, 6, `release` 5); layer 4 counts only where the project has state machines, protocols or concurrency.
- codebase-doctor: the report shows the phase's covered layers with their evidence and its missing layers, each with a technique chosen from the detected stack at run time (the skill lists no techniques per language). A missing layer whose fix is already a check's fix points at that fix. The section is not scored and adds no check.
- codebase-doctor: every check heading carries the layers its PASS gives evidence for (`[L5]`).
- `tests/test-verification-layers.sh`: the reference has seven layers, every check heading is tagged, the phase table names only those layers, and SKILL.md points at the reference without restating the guarantees.

## [0.10.0] - 2026-12-08

### Added
- codebase-doctor: a `design` phase between `setup` and `build`, for an application repo past setup with little source yet (or when the user says the design is starting). It exits when Check 18 passes; the done criteria are read from `references/design-criteria.md`, not restated.
- codebase-doctor: Check 18, "Architecture". In `design` it checks that each design criterion holds, that a current copy of the check script and the stack's dependency linter (dependency-cruiser, import-linter, Cargo workspace boundaries, ...; one root config in a monorepo) exist and run in CI, or both in `prChecks` of `.claude/verification.json` when the repo has no CI. From `build` on it also looks for drift between the code and the map. Each finding names the design step that fixes it (a line starting `design step <id>:`), which design-flow reads. SKIP in `setup` and for repos that are not applications. Details in `skills/codebase-doctor/references/architecture-check.md`.
- codebase-doctor: `scripts/architecture_json.py` writes `.claude/architecture.json` from where the map, the ledgers and the copied check script are (locations only, never a package list) and follows them when they move. It runs in `design`, and later whenever the file exists, also in runs that cannot ask, because the file records no decision. It reports whether the copied script is older than the template.
- `templates/check-architecture.py`: a standard-library check that a project copies with its version stamp and runs in CI: declared paths exist, ledger ids are unique, each ledger entry's component is in the map and its test paths exist (a path has a `/`, `./x` for a file next to the ledger, and is relative to the ledger's folder; other entries are test ids), and the map stays within `--map-max-lines` (default 150). It exits 2 on a declaration or ledger it cannot read.
- codebase-doctor: Check 13 proposes `/architect` and `/statechart` when entering `design`, looking for them in `~/.claude/skills/` too.
- `tests/test-check-architecture.sh` (a pass and a fail case for each check) and `tests/test-architecture-json.sh` (single package, monorepo, moved map, older copy, then the copied script on what was declared); `tests/test-design-flow.sh` also checks that codebase-doctor points at the criteria file without restating it and names only its step ids.

### Changed
- `references/design-criteria.md`: the `structure` criterion accepts the repo's pre-PR checks in place of CI for a repo without CI. `templates/capabilities.yaml` says how `tests` entries are written (a path relative to the ledger's folder, with a `/`, or a test id).
- design-flow: map and ledger go where `.claude/architecture.json` names them, else to the default paths, so a declaration without a `map` key still leaves the default in force.

## [0.9.0] - 2026-12-08

### Added
- design-flow: a skill that runs the architecture phase of an application repo from 0 to 1. It finds the next design step from codebase-doctor's latest report under `.context/repo-setup/doctor/` (or, when the report names none, the first step whose done criterion does not hold) and calls the part for that step (`diagram:typed-diagram`, `/architect` when installed, `workflow:issue-ops`, `/statechart` when installed and the flow is stateful, `workflow:dev-flow`, a fresh probe subagent). Each design decision is an issue under the architecture goal issue; there are no ADR files.
- `references/design-criteria.md`: the design steps, each with a stable id, a goal and one checkable done criterion. It is the one place these criteria are written; design-flow points at it.
- `templates/architecture.md` (purpose, components and responsibilities, boundaries, representative flow; no file or function lists) and `templates/capabilities.yaml` (id, purpose, aliases, component, tests).
- `tests/test-design-flow.sh`: the skill names exactly the criteria file's step ids, does not restate the criteria, and every plugin path it points at exists.

## [0.8.0] - 2026-11-27

### Added
- python-venv: a skill for where a Python venv goes and how to clean venvs up. One question decides the place (will a second repo or a worktree use it? yes → a shared venv per purpose, no → `<repo>/.venv`); it covers the three layers (project, shared, tool-managed), checking a shared venv for conflicts with `uv pip install --dry-run`, never running `uv pip sync` / `--exact` / `uninstall` on one, keeping source clones apart from venvs, and freezing with `uv pip freeze` before deleting. No hook comes with it.
- python-venv: `scripts/venv_inventory.py`, a read-only inventory of every `pyvenv.cfg` under the given roots (default: the shared venv dir and `~`) with size, created and last-change times and whether a dependency file sits next to it. It flags a venv as likely dead when it stopped changing within minutes of creation and has not changed for days (`--stall-minutes`, `--stale-days`), and prints a table or `--json`. A venv with a part it cannot read is marked incomplete and never flagged dead.
- `userConfig.shared_venv_dir` (default `~/.venvs`): where shared venvs go.
- codebase-doctor: the Boundaries table points at python-venv for placing and cleaning up venvs.

## [0.7.0] - 2026-11-20

### Changed
- codebase-doctor writes its report to `.context/repo-setup/doctor/` (was `.context/doctor/`) and first adds `.context/` to `.git/info/exclude`, so the report stays out of git (#83).

## [0.6.0] - 2026-11-17

### Added
- codebase-doctor: project start. In a repo whose tracked files are only documentation and repo metadata, an interactive run asks up to four questions (what the project is, where it runs, who works on it, hard constraints), skipping any the request already answers, then proposes a stack (language, package manager, framework, test runner, lint/format, CI, hosting) with one reason per row. After the user adopts it, the skill writes a 13–15 line "Decided setup" section between `<!-- codebase-doctor:decided-setup -->` markers in CLAUDE.md, creating the file if needed and appending without changing any existing byte. A run that cannot ask (subagent, headless) writes nothing and says the questions were skipped. On later runs, each line that a manifest or config file now states in full is proposed for removal in one grouped proposal; a line that contradicts the repo is kept and reported; free text inside the markers is never touched. The rules live in the new `references/decided-setup.md`.
- codebase-doctor: Check 16 checks that the test runner's watch mode is off by default.

### Changed
- codebase-doctor: Check 16's fix proposes the tools the Decided setup section names (or tools matching the detected stack), in the order hygiene files → linter → formatter → test runner → CI, per area (a remaining section line wins; otherwise what the repo's files point to, else the detected stack), instead of deferring to a project-local setup command. Manifests are found anywhere in the repo, not only at the root. Check 7 rates a missing manifest SKIP for stacks that have none (shell, Makefile, Terraform). The Boundaries table names `context-diet`, `full-test-gate` and `repo-structure-guard`.

## [0.5.1] - 2026-11-17

### Changed
- verification-skill-builder: for a UI, Evidence keeps a screenshot at the checked step, and a failure carries the trace of steps up to it with what was on screen. The feature map is stated as the pass / fail rubric of a run (a feature with an unverified journey is reported as unverified, and expected results are checked against the README, docs or spec where they cover them), and its template gains a keyboard-shortcut line for apps that have shortcuts. The proof step now runs the finished skill several times in a row and records the duration and pass or fail result of each run; a run that passes only sometimes is a defect to fix before hand-over. A new step 6 says to remove or rename a feature's map row and verification step when the feature is removed or renamed.

## [0.5.0] - 2026-10-30

### Added
- verification-skill-builder: writes a project's own `.claude/skills/verify-<app>/` skill that drives the real app the way users do. The generated skill has a Launch that isolates the run (own run directory, production tokens unset, sending or secret-reading commands replaced by logging stand-ins), a read-only Doctor that refuses unsafe runs, a Drive script of real commands, Evidence that observes what a dry-run actually did instead of trusting its name, and a Cleanup that stops only what the run started, keeps the evidence and fails when production state changed. It also seeds a feature map with fixed headings (action → command → observed result, Gotchas), leaves journeys that need credentials or production services as unverified, and is run end-to-end once before hand-over. It builds one only where the app has several commands run in order.
- codebase-doctor: Check 17, "Real-app verification path". Presence only: PASS with a `verify-*` skill and its `features/README.md`, WARN without the map, FAIL without the skill; SKIP in the `setup` phase, for repos with nothing a user runs, or when CLAUDE.md records that none is needed. Weighted in the `build` and `test` phases. The fix proposes verification-skill-builder.

## [0.4.2] - 2026-10-13

### Removed
- codebase-doctor and remote-setup: the eval sets (`evals/`) are no longer shipped. The maintainers keep them locally.

## [0.4.1] - 2026-10-12

### Changed
- remote-setup: the skill description is written on one line (it was a `>-` block). The text is the same; the repo's check measures descriptions only on one line.

## [0.4.0] - 2026-10-11

### Changed
- Messages, skill bodies, references, comments and tests are now in English. Japanese stays only in the skill descriptions' trigger phrases, in data the features need (patterns that match Japanese text, fixtures for Japanese input) and in `README.ja.md`.
- remote-setup: the generated `scripts/remote-setup/*.sh` templates and the messages `setup.sh` prints into the session context (`[remote-setup] ...`) are now in English. Re-running `scaffold.py` overwrites an existing `setup.sh` with the English version; existing `steps.sh` / `environment-setup.sh` are kept as they are
- codebase-doctor: refers to the section of testing's `perspectives-common.md` as section 7, "Project-specific perspectives" (the heading the English testing plugin uses)

## [0.3.0] - 2026-10-11

### Changed
- **プラグインの名前を devtools から repo-setup に変えた。** 開発のどこで使うか（リポの立ち上げ）が名前から分かるようにするため。devtools を入れていたら外して repo-setup を入れる

### Removed
- 使用枠を書き出す mod（`rate-limits`）を workflow プラグインへ移した。書き出し先と形式は変わらない。引き続き使うには workflow を入れる

## [0.2.2] - 2026-10-10

### Changed
- codebase-doctor：testcase-generator が testing プラグインのスキルだと書き添えた

## [0.2.1] - 2026-10-10

### Changed
- remote-setup：ローカルの venv 運用への言及を外し、eval の入力を入れた人が用意できるリポの記述にした

## [0.2.0] - 2026-10-09

### Added
- 使用枠（rate limits）を `/tmp/claude-<uid>/rate-limits.json` へ書き出す mod（`hooks/rate-limits.ts`）。`session.start` と `session.measure` で `five_hour` / `seven_day` の `used_percentage`・`resets_at`・`seen_at` を書く。並列セッションの古い値ではなるべく上書きせず（ロックは無いベストエフォート）、本人専用ディレクトリ内で一時ファイル→`mv -f` で書く

## [0.1.0] - 2026-10-06

### Added
- workflow プラグインから `codebase-doctor`・`remote-setup` を移した。`codebase-doctor` は testing プラグインの `testcase-generator` を名前で参照し、testing が無ければテスト設計の点検（Check 6b）を SKIP にする
