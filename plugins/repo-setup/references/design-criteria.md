# Design done criteria

The architecture phase of an application repo. Each criterion is checked against the repo or its issues. The `design` phase is done when every criterion holds; from `build` on, the same criteria are checked for drift.

"The map" is the architecture map; "the ledger" is the optional capability ledger.

| Id | Goal | Done when |
|---|---|---|
| `purpose` | Everyone builds toward the same use case | The architecture goal issue states the representative use case (who does what, with a concrete input and the result they get) and its success criteria. Success or acceptance criteria without such a use case do not meet it |
| `flow` | The main path and how it fails are understood before code exists | The map has a sequence diagram of the representative flow, failure paths included |
| `structure` | Each responsibility has one home and dependencies point one way | The map lists each component's responsibility (child components included) and, in its boundaries table, what each may use; the dependency rules in the stack's dependency linter config say the same (codebase-doctor's comparison finds no disagreement) and run in CI (or in the repo's pre-PR checks when it has no CI) |
| `contracts` | Components agree on data and behavior at their boundaries | Every boundary's data shape has a schema (or the generator that produces it), and its behavior is written as Gherkin acceptance criteria in issues |
| `slice` | The structure is proven by running code, not by the map | One end-to-end test through every component of the representative flow passes |
| `probe` | A newcomer finds the right place to change | A fresh agent with no context, given 3–5 realistic requests, names the right component for each; every miss led to a fix in the map or the ledger's aliases |
| `parallel` | Work can split without collisions | Each child issue of the architecture goal names the component it changes and the contract it relies on |
