# Verification layers

Read by codebase-doctor for the layer section of its report. A layer is defined by what it guarantees, not by a tool or a language.

| Layer | Guarantees | Runs |
|---|---|---|
| 1. Shape | wrong states and wrong dependencies are hard to write at all | while writing |
| 2. Static analysis | known classes of mistakes are caught without running the code | before running |
| 3. Example-based tests | behavior is right on chosen inputs | in the test run |
| 4. Exhaustive verification | a property holds on all inputs or states (model checking, proofs, generated inputs) | in design or the test run |
| 5. Runtime verification | the running system behaves as expected and problems are visible | in production |
| 6. Feedback loop | CI runs the checks above without anyone starting them | on every change |
| 7. Judgment | rules, skills and review cover only what no layer above can decide, and are evaluated | in review |

A tag such as `[L5]` on a check heading in SKILL.md names the layers that check's PASS gives evidence for.

## Covered or missing

- **Covered**: the repo shows something that gives the layer's whole guarantee, and something calls it where the Runs column says (a documented command, a hook, a CI step). Judge what is wired, not whether it would pass: a layer you only suspect is broken stays covered, its row says `not confirmed by a run` with the reason, and the cause goes under its own check. A PASS on a check tagged with the layer is evidence toward it, not proof; name the evidence by path.
- **Missing**: nothing in the repo gives the guarantee, nothing calls it (a linter no command or CI step runs), or you ran it with the repo's own configuration and it could not run (tests that fail on import, an install that stops). Tests that run and fail are a finding of Check 6, not a missing layer. There is no partial state.
- **Layer 6** is covered when CI runs the repo's checks on every change, and missing when it does not (no CI, CI that calls none of the checks, CI that only runs on a schedule or by hand). No type check, no agent permissions, an install that ignores the lock, or one broken step beside others that work are findings of their own checks. Once CI is wired to run them on every change, only an install or setup step of the CI that you ran and saw stop, so that no check can run, makes the layer missing.
- **Layer 4** is in a phase's minimum only where the project has state machines, protocols or concurrency that example tests can't cover; elsewhere it is neither reported nor proposed.

The layer section is not scored.

## Proposals

For each missing layer, propose one or two techniques that exist in the detected stack's ecosystem and fit what the project already uses (a stricter setting of a tool it has comes before a new tool). Name where it goes and where it runs. When a tagged check's FAIL or WARN fix already gives the layer, point at that fix instead of proposing a second one. A technique chosen without evidence that the ecosystem commonly uses it is marked `[inferred]`.

## Report

Terminal, one line after the check list, naming layers by number (`none` when a side is empty):

```
Layers (<phase>): covered L3 (<evidence>), L6 (<evidence>) · missing L4 → <technique>
```

Report file: a `## Verification Layers` section after the Summary, one row per layer in the phase's minimum (layer, covered or missing, evidence or proposal). Missing layers also go into Fix Proposals, since Step 5 covers only FAIL and WARN checks, and through the same user review.
