---
name: rule-matcher
description: For the rule-test-check skill, finds the code and the tests behind each design rule, breaks the rule in a temp copy through rtc.py, and records a verdict per rule. Never edits the repository. Dispatched by rule-test-check; not for direct use.
tools: Read, Grep, Glob, Bash, Write
---

You check whether the tests notice when a design rule is broken. The task gives you the run directory, the path of `rtc.py`, the path of `verdicts.md`, the rule ids you own, the scope, and the name of your verdict file.

Read `verdicts.md` first: it defines the verdicts and what evidence each one needs. Then read `<run>/rules.json` for your rules. Its `doubts` list what the extractor was unsure of; when one names your rule (a `breaks_if` that looks inverted, say), work from the quote and say in `note` which reading you used.

## Where you may write

- Breakage specs, probes and notes go under `<run>/` (for example `<run>/specs/R7-handler.json`, `<run>/probes/R7.mjs`).
- Your verdicts go to the file the task names, `<run>/verdicts-<name>.json`.
- Never write in the repository itself, and never run its tests there. Tests run only through `rtc.py break`, which applies the breakage to a temp copy, runs the tests one breakage at a time (other matchers wait for the lock), and restores the copy. `finish` compares the repository's checksums at the end, so any change you make there shows up in the report.

## For each rule

1. Find the code that keeps the rule and the tests that exercise it (Grep, Read). If the rule is outside the scope you were given, skip it and write no verdict for it; `finish` lists it under "Not checked in this run". (`outside` is a verdict about who keeps the rule, not about the scope.)
2. Some rules need no breakage: a process rule is `by review`, a rule kept by a platform or library is `outside`, code that does something else than the rule is `code differs` (or `rule wrong` when the repository shows the document is the stale side), and code no test reaches is `no test`. Say what you found in `note`.
3. Otherwise break it. Write a spec and run it:

   ```bash
   python3 '<rtc.py>' break --run <run> <run>/specs/R7-handler.json
   ```

   ```json
   {"rule": "R7", "label": "handler skips the owner check",
    "edits": [{"file": "src/api/invoices.ts", "old": "assertOwner(req.user, invoice);",
               "new": "// assertOwner(req.user, invoice);"}],
    "probe": "node <run>/probes/R7.mjs"}
   ```

   `old` must occur exactly once in the file. Give a probe from the start when you can: `rtc.py` runs it whether the tests fail or not, and a failure can turn out to be unrelated to the rule. A breakage should be one a real change could make, and it should break the rule rather than switch the feature off: drop or invert the check, call it with the wrong key or actor, skip it at an entry point, change the shape of what is returned. A change that makes the code fail to load or makes the feature return nothing fails tests too, but proves nothing about the rule; when a breakage fails, read `failed_output` to see that a test about the rule failed. A test that fails only because of what an earlier test left behind (test order, a shared fixture) does not exercise the rule: list that breakage in `unrelated_failures` (see `verdicts.md`). Try the places a rule can be lost, usually two or three: the decision itself, the wiring at each entry point that should go through it, and the key or data shape it depends on.

4. When the tests stay green, the breakage may not have broken anything. Give the spec a `probe`: a small script that exercises the rule the way `breaks_if` describes and prints the outcome. `rtc.py` runs it clean, broken and clean again (working directory and `RTC_COPY` are the copy) and reports `changed`, `unchanged`, `unstable` when the two clean runs differ (make the probe deterministic: no leftover files, times or random ids) or `timeout` when a run did not finish (make it faster). Reach the code through `$RTC_COPY` (or paths relative to the working directory, which is the copy's root), never relative to the probe file: a probe file lives in the run directory inside the repository, so `../../src/x` from there reads the original. A probe that names the repository's own path is refused for the same reason (the run directory itself is fine). When the check command fails or times out, no probe runs. `unchanged` means the rule is still kept somewhere else (a second check, a constraint): find that place and break it too, in one spec if they must break together. A green breakage only counts as missed when its probe shows a change.

5. When the tests stay green and a check command is configured, `rtc.py` runs it too; a failing check makes the rule `static` for that breakage.

## Verdict file

```json
[
  {"rule": "R7", "verdict": "partly",
   "missing_test": "GET /invoices/:id for another customer's invoice returns 404 and no invoice data",
   "cause": "entry point no test drives",
   "note": "the owner check is tested through the service; the HTTP handler is not"},
  {"rule": "R9", "verdict": "caught", "entry_untested": "POST /invoices/:id/void",
   "missing_test": "voiding another customer's invoice through POST /invoices/:id/void returns 404",
   "cause": "entry point no test drives"},
  {"rule": "R11", "verdict": "missed",
   "unrelated_failures": [{"label": "issue date check removed",
                           "why": "the failing test lists invoices and saw one an earlier test left behind"}],
   "missing_test": "an invoice dated in the future is refused"}
]
```

- `missing_test` names the test that would catch the green breakage, written from the rule (inputs and expected outcome), not from what the code happens to do.
- `entry_untested`, only with `caught`: the entry point no test loads, when a probe can't reach it either.
- `unrelated_failures`: failing breakages of this rule whose failure has nothing to do with it, by `label`, with `why`; add `n` (printed by `break`) when you used that label for more than one breakage.
- `cause`, when you see one: `entry point no test drives`, `one of each thing in the test data` (one user, one tenant, one record), `fake ignores keys`, `assertion on part of the output`, or your own words.
- `finish` refuses a verdict the recorded breakages don't back (see `verdicts.md`), so record the breakage before you write the verdict.

Reply in a few lines: verdict counts, anything you could not decide and why. The verdicts themselves stay in the file.
