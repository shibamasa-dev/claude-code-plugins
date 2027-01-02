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
| `codebase-doctor` | Checks whether a repo has the basics in place (tests, CI, lint, initial security settings, …). In an empty repo it asks the purpose, proposes a stack and records it in CLAUDE.md. In an app repo's design phase it checks the [design criteria](references/design-criteria.md) (from build on, also that each measurement the map's Qualities section names exists and is wired into CI, the pre-PR checks or the place the map names, reading the config only), lists where the design map's components and boundaries and the dependency-cruiser rules disagree (without picking a side), writes `.claude/architecture.json` (where the map, ledgers and check script are), copies a check script for CI and proposes the stack's dependency linter; past design, an app that has a design map but no `.claude/architecture.json` gets the command that writes it as a proposed fix. Its report also shows which [verification layers](skills/codebase-doctor/references/verification-layers.md) the phase needs are covered or missing, with a technique for the detected stack for each missing one. Its Testing check grows with the phase: nothing in setup, a test policy drafted from the design document in design, test files and the design's entry points checked against that policy in build, and at the test milestone a recommendation of the rule-to-test check and the module map with their cost. In test and release it checks that the project has a trouble table (presence only). In a repo that holds several independent projects it audits one project folder at a time, with that folder's own phase |
| `design-flow` | Runs the architecture phase of an app repo from 0 to 1: finds the next design step from the codebase-doctor report and uses the part for that step (a skill, or a fresh subagent for the probe step); right after the use case it proposes the quality targets that the app's use calls for (none for a small tool when its use says so), each with where Claude measures it, and records the accepted ones in the map's Qualities section; the map it writes can give a component child components one level down and states boundaries as a table of which component may use which; it first gathers design material that already exists (unmerged or unpushed branches, documents under other names, decisions in issues); each design decision is an issue, not an ADR file (a decision table in the goal issue when the goal is itself a child issue). The done criteria are in [`references/design-criteria.md`](references/design-criteria.md) |
| `remote-setup` | Creates a setup scaffold for cloud environments such as claude.ai/code and Cowork |
| `verification-skill-builder` | Writes a project's own `verify-<app>` skill that drives the real app in script order in an isolated run, keeps observed evidence, and maps each feature as action → command → result. It owns the project's trouble table (`docs/operations/troubles.md`: expected trouble, how it is noticed, which log narrows the cause, date last caused and confirmed), created with no rows, and gives the verify skill a step per row that causes the trouble in the isolated run and records the date when the log pointed to the cause |
| `module-map` | Builds a 3D map of a TypeScript repository as a private Artifact and refreshes it after a merge: its discs are the components of the design map, its red lines what the dependency rules forbid, and its colors how many deliberate breakages the tests notice. See [Module map](#module-map) |
| `python-venv` | Decides where a venv goes (the repo's `.venv`, or a shared venv per purpose when another repo or a worktree uses it), adds packages to a shared venv without breaking it, and cleans up dead venvs: a read-only inventory, `uv pip freeze`, then delete |

The test-design check in `codebase-doctor` (Check 6b) and its test policy (Check 6) read where test artifacts belong from the `testcase-generator` skill in [testing](../testing/README.md), and at the test milestone it recommends that plugin's `rule-test-check`. Without the testing plugin, Check 6b is SKIPPED (excluded from the score), the test-policy part of Check 6 is reported as not checked, and the report says the rule-to-test check is not available.

### Module map

| Element | Meaning |
|---|---|
| Disc | A component of the design map, under its id (its path under the settings' root). Thick rim: dangerous cases were tried on it |
| Inner ring | A child component of the design map, inside its parent's disc. The parent's own files lie on the disc outside the rings |
| Ball | A source file; its size is the number of lines |
| Color | How many deliberate breakages (a flipped comparison, a removed call) the tests notice: green 80% or more, yellow 50% to 80%, red under 50%. Wireframe: no test loads the file. Gray: not measured |
| White dots around a ball | One test each, for that file |
| Line, red line | A dependency; one that the repository's dependency rules forbid (dependency-cruiser's own verdict) |
| Box, dashed ring, dashed line | External service; component of the design map with no source file yet; link known only from the design |
| Red `!` | A dangerous case was tried on the file and the tests did not notice |
| Light beam | The file changes often and is under 80%: where a new test helps most |

Drag slides the map, wheel or pinch zooms, a click on a disc, a ball or an inner ring's name opens its responsibility, the sections of the design map about it, test strength (summed over a component and over each child, with the files no test loads counted apart), tests, dependencies and PRs, the legend filters, and the slider at the bottom replays the merged PRs.

**Green is not a pass mark.** The breakages are mechanical. A file whose tests notice all of them can still let a dangerous behavior through, which is what the `!` badges are for.

Modules, their responsibilities and the allowed directions are written once: in the design map (`design-flow`'s step `structure`, found as codebase-doctor finds it, in the project's own folder) and in the dependency linter's config in the settings' root. Changing either changes the next page. Without a design map the skill sends you to `design-flow`; when the rules tell apart units the map does not name, the build stops and prints the rows to add to the map. A small settings file holds the rest (test command, labels in your language, the Artifact's URL). In a repository that holds several projects, each project has its own settings file (whose root is a folder of that project), map and Artifact, all named `Module map: <repository> / <project>` (in your language), and every command takes `--project <the project's folder>`. A settings file from before the design map (one listing `modules` with `mayUse`) gets a note from `check`, `build` and `hash` saying where each key now goes; the map ignores those keys.

Scripts do the reading and measuring, without AI. They read the default branch on origin at one commit and break a copy in a temporary folder, so your files and uncommitted work are not touched. The copy is removed at the end and when the run is interrupted; what a killed run leaves is removed by the next one. A refresh measures again a file when it changed, or when a test that loads it, or anything that test loads, changed, and every file when a data or config file (json, yaml, toml, csv, .env) or a file the code names changed, since a test may read it; it keeps the other results, and what the time limit did not reach is gray. A breakage counts as noticed when a test fails or the tests hang. One that stops the test command before any test fails (a type check, or a signal) is left out of the share, as mutation testing tools treat a compile error, and the file's details say how many were left out.

Measured on an internal TypeScript server (38 source files, 190 tests, 289 breakages; Apple silicon, 12 cores, other work running), with Claude Opus 5.5:

| | Time of the scripts | Output tokens of Claude | Cost of the session |
|---|---|---|---|
| First build, creating a new Artifact and its database | 483 s | 2,885 | $0.81 |
| Refresh after a merge that changed one file (the merge included) | 195 s (10 files, 79 breakages: the changed file and the files loaded by the same tests) | 2,248 | $0.62 |

Each session also read 0.45 to 0.8 million input tokens, almost all from the prompt cache. The time is mostly (number of breakages) × (time of one run of all tests), up to 14 breakages per file.

## Hooks

The first hooks of this plugin, all for `module-map`. They act only in a repository whose default branch has the module map's settings file (or, before its first merge, the working tree) and whose map was published from this machine; elsewhere they return before reading anything from the network. Each map is followed on its own, so a merge that touches one project asks about that project's map only.

| Hook | When | What it does |
|---|---|---|
| `refresh.py` | after `gh pr merge` or a connector's `merge_pull_request` | Fetches the default branch and, when the merge touched what the page was built from (the mapped folder, the design map, the dependency rules or the settings file), marks it. A file in the mapped folder that is neither code nor read by a test (a README) does not count |
| | Claude is about to stop | Asks once per merge to refresh the map; a merge you chose not to refresh is not asked about again |
| | a session starts | Tells Claude how many merges the map is behind, for PRs merged on GitHub's site |

## Configuration

`userConfig` keys, set when you enable the plugin or later with `/plugin`:

| Key | Default | Meaning |
|---|---|---|
| `shared_venv_dir` | `~/.venvs` | Folder for venvs that more than one repo or worktree uses, one per purpose. python-venv puts shared venvs here and its inventory scans it. Empty means `~/.venvs` |
| `module_map_settings` | `.claude/module-map.json` | Where module-map's settings file is, from the project's folder. To keep it outside the repository (then one map per repository), use a path with `{repo}`, such as `~/module-maps/{repo}.json`. Its fields are in [references/settings.md](skills/module-map/references/settings.md) |

### Where files go

| What | Where |
|---|---|
| codebase-doctor reports | `.context/repo-setup/doctor/` in the repo (`.context/repo-setup/doctor/<project path>/` when the audit is of one project in a repo that holds several); the skill adds `.context/` to `.git/info/exclude` first, so they stay out of git |
| What the skills set up for you to commit | in the repo: the Decided setup section of `CLAUDE.md`, the architecture map `docs/design/architecture.md` and capability ledger `capabilities.yaml` (in a monorepo, `<pkg>/capabilities.yaml` in the packages that need one) (design-flow; in the project's folder when the repo holds several projects; elsewhere when `.claude/architecture.json` says so), `.claude/skills/verify-<app>/`, the trouble table `docs/operations/troubles.md` in the project's folder (verification-skill-builder, created with no rows), `scripts/remote-setup/` |
| What codebase-doctor writes or copies for an app's design | `.claude/architecture.json` (generated; don't edit it), and on approval a copy of [`templates/check-architecture.py`](templates/check-architecture.py) for CI (for GitHub Actions, `.github/scripts/check-architecture.py`; for one project in a repo of several, `<project>/scripts/architecture/check-architecture.py`, and `.claude/architecture.json` in the project's folder) |
| The log of the generated setup script | `~/.cache/remote-setup/<repo>.log` on the machine that runs it |
| The module map's last results, the published commit, the TypeScript parser | `module-map/` in the plugin data directory (`~/.claude/plugins/data/<plugin id>/`) |
| The module map's page before it is published | the session scratchpad |
| The copy the module map breaks | the OS temp area, removed after each run |
| The module map, and one record per refresh (PR, commit, date, files per color) | your Artifact and its database |

python-venv writes nothing itself: its inventory script only reads. The frozen `requirements-frozen-<venv name>-<date>.txt` it asks for goes next to the venv being deleted.

Uninstalling the plugin from the last place it is installed deletes its data directory, unless you pass `--keep-data`; the module map's next build then measures everything again. The other files above, and the Artifact, stay.

## Limitations

These are the module map's:

- TypeScript only for now. JavaScript files are ignored
- A component's id must be its path under the settings' root; a component named otherwise is drawn as planned, and its files as unclassified
- The map draws two levels, components and their children. The units the rules tell apart come only from the paths the rules start from (a rule's `from`); a layer the rules only point to is not one, and folders alone never make one. A unit the rules draw inside another unit or a child is a third level: the rows to add put its files in the unit or child that holds it, and the build stops until the rule is widened to that unit or child, or the inner unit is moved up to be a child of its own
- Directions are read from dependency-cruiser's config in the settings' root, run from the repository's own install (`test.setup` installs it). Without that config no direction is checked, and the page says so
- The test command and the setup command come from the settings file and run as they are. Use it on repositories you trust
- "A test loads the file" is read from the imports. A file reached only through a child process or a computed `import()` shows as not loaded. So does a JSX runtime a `.tsx` file reaches through a local `jsxImportSource`, and an import is resolved by the kind of the file it is in (a dynamic `import()` in a `.cts` file takes the `require` condition of a package's `exports`)
- A refresh measures a file again when a data or config file changes, or a file the code names. A file a test reaches only through a path it builds at run time does not count; `--full` measures everything again
- The page contains file names, test names and PR titles. It is private until you share it
- The page loads three.js from jsDelivr (with integrity hashes), so it needs a connection and WebGL
- A source file that is a symbolic link out of the mapped folder is not broken, so it stays gray
- One run of all tests is needed per breakage. With a suite that takes minutes, raise `timeLimitSeconds` and build again to continue, or point the test command at the fast tests
- Tests that fail now and then distort the colors
- When every test is skipped, nothing is measured and the page says so, as when the tests fail
- With node's runner, a test that only holds subtests is not counted itself
- A map refreshed on another machine is not known here: the hooks compare with what this machine published last
- The history records in the Artifact's database are not shown on the page yet

## Requirements

macOS or Linux, `python3` (3.9 or later), `git`, `gh`; for module-map, Node.js with `npm` (tested with Node 24; its parser is installed once from a lockfile), a remote named `origin`, a test runner that can write a JUnit report and a Claude plan with Artifacts; `uv` for python-venv's install and freeze steps (the inventory needs only `python3`); the `workflow` and `diagram` plugins from this marketplace for design-flow's steps, and `/architect` and `/statechart` where installed

## Tests

```bash
bash plugins/repo-setup/tests/run-all.sh   # the module map's tests need Node.js 22.18 or later and npm
```
