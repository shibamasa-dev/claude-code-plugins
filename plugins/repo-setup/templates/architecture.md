# Architecture

<!-- Keep this map short: responsibilities, boundaries and one flow. No file or function lists; the code is the source for those. -->

## Purpose

<!-- One or two sentences, and a link to the architecture goal issue that holds the representative use case and its success criteria. -->

## Qualities

<!-- How the app is used, in a sentence or two (the use case itself stays in the goal issue). Then either "Nothing beyond the flow working", with the reason from that use, or one line per requirement the user accepted: the requirement, the fact of the use behind it, and where it is observed (a test path, a gate step and when it runs, or a production metric and how it is read). Example: "A month's import (about 200k rows) finishes before the 9:00 report: `tests/perf/import.test.ts`, nightly job `perf`". -->

## Components

<!-- One row per component. Its id is its path in the code. A component may have child components, one level down: a child's id is its path under its parent's id. Example: `core` owns orders, and its children `core/domain`, `core/app`, `core/adapters` and `core/main` are its layers, each with its own row. -->

| Component | Responsibility |
|---|---|
| `<id>` | <!-- what it owns; one owner per piece of state --> |

## Boundaries

<!-- One row per component, with the components it may use; a component without a row uses none. Directions count between top-level components and between children of one parent. Example rows: `core/app` may use `core/domain`; `core/domain` may use nothing. The dependency linter config follows this table, and codebase-doctor reports where the two differ. Under the table, the contract at each boundary (point at the schema or its generator). -->

| Component | May use |
|---|---|
| `<id>` | `<id it may use>` |

## Representative flow

```mermaid
sequenceDiagram
  %% The main path of the representative use case, failure paths included (alt/else)
```
