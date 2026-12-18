# The settings file

JSON, holding only what neither the design map nor the dependency rules hold. It is at `.claude/module-map.json` in the project's folder (the setting `module_map_settings`), so each project of a repository has its own. Paths are relative to `root` and use `/`.

```json
{
  "root": "server",
  "title": "Orders service",
  "lang": "en",
  "artifact": "https://claude.ai/artifact/…",
  "exclude": ["**/testdata/**"],
  "test": {
    "setup": "npm ci",
    "command": "node --test --test-reporter=junit --test-reporter-destination={report} \"**/*.{test,spec}.ts\"",
    "timeLimitSeconds": 1200
  },
  "external": [{"id": "PostgreSQL"}],
  "links": [["app", "PostgreSQL"], ["app", "invoices"]],
  "dangerousCases": [
    {"file": "src/app/cancel.ts", "what": "A shipped order can be cancelled", "noticed": false, "sourceHash": "0123456789abcdef"}
  ]
}
```

| Field | Meaning | When left out |
|---|---|---|
| `root` | Folder the map covers, from the project's folder: the component ids of the design map are paths under it, the dependency rules' config is in it, and the tests run there | the project's folder |
| `language` | `typescript` | `typescript` |
| `title`, `lang`, `labels` | Page title, its language code, and any text of the page under the keys of [labels.json](../scripts/labels.json) | English; the title is `mapTitle` (`Module map`), the repository's name, and the project's folder when it is not the top: `Module map: my-monorepo / apps/billing` |
| `artifact` | URL of the published map | needed for a refresh |
| `tests` | Globs of the test files | `**/*.test.*`, `**/*.spec.*`, `**/__tests__/**` |
| `exclude` | Globs of files that are not source: test helpers, fixtures, generated code, tool settings | nothing |
| `test.setup` | Run once in the temporary copy. It must install the repository's dependencies when the rules need dependency-cruiser | nothing is run |
| `test.command` | Runs every test file that `tests` names, and writes a JUnit report to `{report}`. A test the command leaves out counts as not noticing anything | required |
| `test.timeLimitSeconds` | For one run of the tests, and again for all breakages together | 1200 |
| `external` | Services outside the code, drawn as boxes | |
| `links` | Dashed lines known only from the design, as `[from, to]` between components and external services; a link to a child component is drawn from its parent's disc | |
| `dangerousCases` | Cases really tried: the file, what must not happen, whether the tests noticed, and the hash `map.py hash <file>` printed then | |

Modules (`modules`), planned modules (`planned`) and their directions (`mayUse`) are not settings: they are the rows of the design map's components and boundaries tables and the dependency rules, so that they are written once. A settings file that still has them gets a note from `check`, `build` and `hash` saying where each goes; the map ignores them.

## Test commands that write the report

| Runner | Command |
|---|---|
| node | `node --test --test-reporter=junit --test-reporter-destination={report} "**/*.{test,spec}.ts"` |
| vitest | `npx vitest run --reporter=junit --outputFile={report}` |
| jest | `JEST_JUNIT_OUTPUT_FILE={report} JEST_JUNIT_ADD_FILE_ATTRIBUTE=true npx jest --reporters=jest-junit` (needs the package `jest-junit`) |

Match the node globs to the repository's test files. The tests run many times, once per breakage. Leave out tests that reach a real service.
