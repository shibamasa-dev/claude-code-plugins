# module-map

English | [日本語](README.ja.md)

A 3D map of one repository as a private Artifact: which modules and files exist, what depends on what, which tests would notice a mistake, and how the code grew PR by PR. For people who let an agent write most of the code and want to keep the overview.

## Install

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install module-map@shibamasa-plugins
```

Then ask Claude in the repository: "make a module map". Claude drafts a config file that divides the repository into modules, you approve it, and the map appears as an Artifact only you can open.

## What the map shows

| Element | Meaning |
|---|---|
| Disc | A module, under its real path. Thick rim: dangerous cases were tried on it |
| Ball | A source file; its size is the number of lines |
| Color | How many deliberate breakages (a flipped comparison, a removed call) the tests notice: green 80% or more, yellow 50% to 80%, red under 50%. Wireframe: no test loads the file. Gray: not measured |
| White dots around a ball | One test each, for that file |
| Line, red line | A dependency; one against the direction the config file declares |
| Box, dashed ring, dashed line | External service; module that is only planned; link known only from the design |
| Red `!` | A dangerous case was tried on the file and the tests did not notice |
| Light beam | The file changes often and is under 80%: where a new test helps most |

Drag slides the map, wheel or pinch zooms, a click on a disc or ball opens its role, tests, dependencies and PRs, the legend filters, and the slider at the bottom replays the merged PRs.

**Green is not a pass mark.** The breakages are mechanical. A file whose tests notice all of them can still let a dangerous behavior through, which is what the `!` badges are for.

## Skills

| Skill | Use it for |
|---|---|
| `module-map` | First setup, and refreshing the map |

## Hooks

They act only in a repository that has the config file and whose map was published from this machine.

| Hook | When | What it does |
|---|---|---|
| `refresh.py` | after `gh pr merge` or a connector's `merge_pull_request` | Fetches the default branch and, when the mapped folder changed, marks the merge |
| | Claude is about to stop | Asks once per merge to refresh the map |
| | a session starts | Tells Claude how many merges the map is behind, for PRs merged on GitHub's site |

## How it is measured

Scripts do the reading and measuring, without AI. They read the default branch on origin at one commit and break a copy in a temporary folder, so your files and uncommitted work are not touched. The copy is removed at the end and when the run is interrupted; what a killed run leaves is removed by the next one.

A refresh measures again a file when it changed, or when a test that loads it, or anything that test loads, changed. It keeps the other results. What the time limit did not reach is gray.

Measured on an internal TypeScript server (38 source files, 190 tests, 289 breakages; Apple silicon, 12 cores, other work running), with Claude Opus 5.5:

| | Time of the scripts | Output tokens of Claude | Cost of the session |
|---|---|---|---|
| Drafting the config, up to the user's approval | - | 5,531 | $0.59 |
| First build, publishing onto an existing Artifact | 501 s | 4,475 | $1.44 |
| Refresh after a merge that changed one file (the merge included) | 203 s (10 files, 79 breakages: the changed file and the files loaded by the same tests) | 2,098 | $0.60 |

Each session also read 0.5 to 0.8 million input tokens, almost all from the prompt cache. Creating the Artifact and declaring its database were not part of these runs. The tokens of the refresh were measured when it still measured only the changed file (21 s); the steps Claude takes are the same.

The time is mostly (number of breakages) × (time of one run of all tests), up to 14 breakages per file.

## Configuration

| Key | Default | Meaning |
|---|---|---|
| `config_path` | `.claude/module-map.json` | Where the map's config file is. To keep it outside the repository, use a path with `{repo}`, such as `~/module-maps/{repo}.json` |

The fields of the config file, with an example and test commands for node, vitest and jest, are in [references/config.md](skills/module-map/references/config.md).

### Where files go

| What | Where |
|---|---|
| Results of the last measurement, the published commit, the TypeScript parser | the plugin data directory (`~/.claude/plugins/data/<plugin id>/`). Uninstalling the plugin from the last place it is installed deletes it, unless you pass `--keep-data`; the next build then measures everything again |
| The page before it is published | the session scratchpad |
| The copy that is broken | the OS temp area, removed after each run |
| The map, and one record per refresh (PR, commit, date, files per color) | your Artifact and its database. They stay after uninstalling |

## Limitations

- TypeScript only for now. JavaScript files are ignored
- The test command and the setup command come from the config file and run as they are. Use the plugin on repositories you trust
- "A test loads the file" is read from the imports. A file reached only through a child process or a computed `import()` shows as not loaded
- The page contains file names, test names and PR titles. It is private until you share it
- The page loads three.js from jsDelivr (with integrity hashes), so it needs a connection and WebGL
- A source file that is a symbolic link out of the mapped folder is not broken, so it stays gray
- One run of all tests is needed per breakage. With a suite that takes minutes, raise `timeLimitSeconds` and build again to continue, or point the test command at the fast tests
- Tests that fail now and then distort the colors
- With node's runner, a test that only holds subtests is not counted itself
- A map refreshed on another machine is not known here: the hooks compare with what this machine published last
- The history records in the Artifact's database are not shown on the page yet

## Requirements

- macOS or Linux, `python3` 3.9 or later, `git`, Node.js with `npm`, tested with Node 24 (the parser is installed once from a lockfile)
- A remote named `origin`, and a test runner that can write a JUnit report
- A Claude plan with Artifacts

## Tests

```bash
bash plugins/module-map/tests/run-all.sh   # needs Node.js 22.18 or later (it runs .ts tests) and npm
```
