# Verdicts

One verdict per rule. The reader acts on it: a `missed` or `partly` rule gets a new test, a `code differs` rule gets a decision about which side is right. So a verdict has to rest on something the reader could rerun. `rtc.py finish` refuses the four verdicts that need breakage evidence when the recorded breakages don't show it.

| Verdict | Meaning | Evidence `finish` checks |
|---|---|---|
| `caught` | Every breakage of the rule made a test fail. With `entry_untested` (see below), only the decision is known to be caught | at least one failing breakage, and no green breakage whose probe changed |
| `partly` | Some ways of breaking it are caught, others are not (often: the decision is tested, one entry point is not) | one failing breakage and one green breakage whose probe changed |
| `missed` | Tests exist around the rule, and none notices when it breaks | one green breakage whose probe changed, and no failing breakage |
| `no test` | No test reaches the code that keeps the rule | none; say in `note` how you looked |
| `static` | A type or dependency check fails on the breakage while the tests stay green | a breakage the check command failed on |
| `by review` | A process rule no code keeps (approvals, who signs off) | none |
| `outside` | Kept by a platform, a proxy or a library, not by this code (a rule outside the requested scope gets no verdict at all) | none; name what keeps it |
| `code differs` | The code does something other than the rule says, and nothing shows which side is stale | none; cite the code line |
| `rule wrong` | The document is the stale or contradictory side: it contradicts itself, or the repository records a later decision | none; cite what shows it |

## Telling them apart

- **A green breakage is not yet a miss.** If the probe prints the same thing with and without the breakage, the rule is still kept somewhere else (a second check, a database constraint, a default). Find that place and break it as well. Only a green breakage that changed behavior counts against the tests.
- **A failure counts only when the failing test exercises the broken behavior.** Read `failed_output`: when the test that failed has nothing to do with the rule and failed because of what an earlier test left behind (test order, a shared fixture, a global), the breakage did not get caught. Name it in the verdict's `unrelated_failures` with its label and why (and its number `n` from `break`'s output when that label was used for more than one failing breakage of the rule); `finish` then counts it as green, so its probe decides between `missed` and `partly`, and the report lists it for the user. Give such a breakage a probe: `rtc.py` runs it, and the check command, on failing breakages too, so a discounted breakage can still show `static`. A check that fails on a breakage a test caught is no evidence of `static`.
- **A breakage has to break the rule, not the feature.** It should make the `breaks_if` outcome possible: another team's note shows up, a viewer's edit goes through. A change that makes the code fail to load, crash, or return nothing at all also fails tests, but it shows that the feature is tested, not that the rule is. Read `failed_output`: a failing assertion about the rule counts; an import error or a crash before any test ran does not, so rewrite the breakage.
- **Timeouts are not catches, and not misses.** `rtc.py` records a test run, a check or a probe that hit its time limit as `timeout`, never as `fail` or `changed`, and `finish` takes none of them as evidence. Rerun it alone or leave the rule undecided and say so.
- **An unstable probe shows nothing.** `rtc.py` runs the probe clean, broken, then clean again. When the two clean runs differ (the probe leaves files behind, prints times or random ids), the result is `unstable`; make the probe deterministic and break again.
- **`missed` against `no test`**: `missed` when some test runs the code but asserts too little or uses data that can't show the break; `no test` when no test runs it at all.
- **`code differs` against `rule wrong`**: both mean the code and the rule disagree. `rule wrong` needs evidence in the repository that the document is the side left behind (a dated decision in a comment, a changelog entry, a second statement in the document); otherwise it is `code differs`, and a person decides.
- **A rule under several entry points** is `caught` only when each entry point was tried. When you break an entry point and its probe shows the change while the tests stay green, the rule is `partly`. When no test loads an entry point at all and a probe can't reach it either (it needs the whole server running, say), the decision may still be caught: record `caught` with `entry_untested` naming the entry point, and the missing test that would load it. The summary counts these apart from `caught`, because the rule can still be lost at that entry point.

## Causes worth naming

The hand trial this skill comes from found that most misses had one of four causes. Name the cause when you see it; the reader fixes a cause once and many rules at a time.

- **Entry point no test drives**: the decision is tested, but the route, command or job that should call it is not.
- **One of each thing in the test data**: one user, one tenant, one record. A filter that drops the "other" never shows.
- **Fake ignores keys**: a fake store or client returns the same thing whatever id it is asked for, so a wrong key goes unnoticed.
- **Assertion on part of the output**: the test checks one field, and an extra or wrong field passes.
