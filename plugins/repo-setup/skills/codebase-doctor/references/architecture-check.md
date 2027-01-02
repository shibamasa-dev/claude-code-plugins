# Check 18: Architecture

Read by codebase-doctor for Check 18. The design steps and their done criteria are in the plugin's `references/design-criteria.md`; this file says how the doctor checks them and the machinery around them.

## What holds

"The gate" below is CI, or `prChecks` in `.claude/verification.json` when the repo has no CI.

- **Design criteria**: each row of the criteria file, judged against the repo and its issues. One the repo cannot show (the `probe` run, for example) is reported as unverified, never as met.
- **Locations**: `.claude/architecture.json`, written by the generator command in SKILL.md (Check 18). People don't edit it.
- **Check script**: a copy of the plugin's `templates/check-architecture.py`, no older than the template, and run by the gate.
- **Dependency linter**: the stack's tool (dependency-cruiser for JS/TS, import-linter for Python, Cargo workspace crate boundaries for Rust; otherwise what the ecosystem commonly uses, marked `[inferred]`), configured and run by the gate. In a workspace of one language (one workspace definition at the project root), one config at that root holds both the cross-package and the in-package rules. Projects in different languages are not one workspace: each keeps its own stack's linter and config, and each is checked on its own. The rules are project content: the doctor does not judge them, but it compares them with the map (below).
- **Map and rules agree** (dependency-cruiser): the design map is the source of truth, and the rules should say what its components and boundaries table say. `scripts/boundaries.py` prints one line per disagreement:
  - `rules-finer`: the rules tell apart files of one component that the map does not name, followed by the rows to add (child components and their boundaries rows, as the rules have them), or the files no child can name (two units in one folder). A unit the rules draw inside another unit or a child is a third level the map cannot name: its files are proposed as part of the unit or child that holds it, and the line says to widen the rule to that unit or child, or to move the inner unit up to be a child of its own
  - `map-allows`: a boundaries row lets a component use another, and the named rule forbids it
  - `rules-allow`: the rules let a component use a sibling (top-level components among themselves, children of one parent among themselves), and no boundaries row states it
  A map whose boundaries are prose only gets a note that directions were not compared. The doctor does not pick a side: each line is a finding for the user, who changes the map (through design-flow) or the rules.

## Presence and drift

In `design` the check asks whether each piece exists and whether the map and the rules agree. From `build` on it also asks whether the code has moved away from them: a component or package the code has that the map lacks (or the reverse), what the copied script reports when run, a linter or script step that left CI, and a measurement the map's qualities section names that is missing or that neither the gate nor the place the section names runs. For that last one, read the test files and the CI or job config only: never run the measurement, read run history or query production. A production metric counts as present when the instrumentation or the saved query it names is in the repo; whether anyone reads it is reported as unverified. A section that says nothing is needed has nothing to drift, and a measurement the section says starts later (after the first deploy, say) is not drift before then. The phase does not change the rating, only how loudly it is reported.

## Rating

- **PASS**: every criterion holds (unverified ones named), the check script is current and the linter runs, map and rules agree, and there is no drift
- **WARN**: some of it holds; or the script copy is older than the template; or map and rules disagree
- **FAIL**: none of the criteria hold and neither the script nor the linter is in place

## Findings

Write each finding as one line that names the design step that fixes it, by its id in the criteria file:

```
- design step `<id>`: <what is missing or drifted, with the path>
```

design-flow reads these lines to pick its next step. The script, the linter, their place in the gate and each disagreement between map and rules belong to step `structure`; a ledger whose aliases miss the words requests use belongs to `probe`; a missing qualities section and a measurement missing or not run belong to `qualities`.

## Fixes

- Unmet criteria and drift: run `repo-setup:design-flow`, which takes the first step the report names.
- `.claude/architecture.json` missing past `design`, and the dry run finds a map: the generator command in SKILL.md (Check 18). The finding names that command instead of a design step, since no step writes the file.
- Check script missing or older: propose a copy of the template, stamp line kept, under the project root, where the generator finds it: for GitHub Actions and a project at the repo root, `.github/scripts/check-architecture.py`; for a project in a subfolder, `<project>/scripts/architecture/check-architecture.py` (a subfolder, so a layout rule against scripts directly under `scripts/` is not hit). Finished once the generator declares it as current and the gate runs it with `--root <project root>` (the default `.` when that is the repo root).
- Linter missing: install the stack's tool and add it to the gate; its rules come out of design step `structure`.
- `/architect` and `/statechart` missing in `design`: Check 13.
