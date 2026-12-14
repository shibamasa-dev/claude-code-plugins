# Check 18: Architecture

Read by codebase-doctor for Check 18. The design steps and their done criteria are in the plugin's `references/design-criteria.md`; this file says how the doctor checks them and the machinery around them.

## What holds

"The gate" below is CI, or `prChecks` in `.claude/verification.json` when the repo has no CI.

- **Design criteria**: each row of the criteria file, judged against the repo and its issues. One the repo cannot show (the `probe` run, for example) is reported as unverified, never as met.
- **Locations**: `.claude/architecture.json`, written by the generator command in SKILL.md (Check 18). People don't edit it.
- **Check script**: a copy of the plugin's `templates/check-architecture.py`, no older than the template, and run by the gate.
- **Dependency linter**: the stack's tool (dependency-cruiser for JS/TS, import-linter for Python, Cargo workspace crate boundaries for Rust; otherwise what the ecosystem commonly uses, marked `[inferred]`), configured and run by the gate. In a workspace of one language (one workspace definition at the project root), one config at that root holds both the cross-package and the in-package rules. Projects in different languages are not one workspace: each keeps its own stack's linter and config, and each is checked on its own. The rules are project content: the doctor checks that the config exists and runs, never what it says.

## Presence and drift

In `design` the check asks whether each piece exists. From `build` on it also asks whether the code has moved away from them: a component or package the code has that the map lacks (or the reverse), what the copied script reports when run, and a linter or script step that left CI. The phase does not change the rating, only how loudly it is reported.

## Rating

- **PASS**: every criterion holds (unverified ones named), the check script is current and the linter runs, and there is no drift
- **WARN**: some of it holds; or the script copy is older than the template
- **FAIL**: none of the criteria hold and neither the script nor the linter is in place

## Findings

Write each finding as one line that names the design step that fixes it, by its id in the criteria file:

```
- design step `<id>`: <what is missing or drifted, with the path>
```

design-flow reads these lines to pick its next step. The script, the linter and their place in the gate belong to step `structure`; a ledger whose aliases miss the words requests use belongs to `probe`.

## Fixes

- Unmet criteria and drift: run `repo-setup:design-flow`, which takes the first step the report names.
- Check script missing or older: propose a copy of the template, stamp line kept, under the project root, where the generator finds it: for GitHub Actions and a project at the repo root, `.github/scripts/check-architecture.py`; for a project in a subfolder, `<project>/scripts/architecture/check-architecture.py` (a subfolder, so a layout rule against scripts directly under `scripts/` is not hit). Finished once the generator declares it as current and the gate runs it with `--root <project root>` (the default `.` when that is the repo root).
- Linter missing: install the stack's tool and add it to the gate; its rules come out of design step `structure`.
- `/architect` and `/statechart` missing in `design`: Check 13.
