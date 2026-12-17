# The config file

JSON. Paths are relative to `root` and use `/`.

```json
{
  "root": "server",
  "title": "Orders service",
  "lang": "en",
  "artifact": "https://claude.ai/artifact/…",
  "exclude": ["**/testdata/**"],
  "test": {
    "setup": "npm ci",
    "command": "node --test --test-reporter=junit --test-reporter-destination={report} \"**/*.test.ts\"",
    "timeLimitSeconds": 1200
  },
  "modules": [
    {"id": "http", "paths": ["src/http"], "role": "Turns requests into calls to app and results into responses", "design": ["3.1 Routes"], "mayUse": ["app", "domain"]},
    {"id": "app", "paths": ["src/app"], "role": "One function per thing a user can do", "mayUse": ["domain"]},
    {"id": "domain", "paths": ["src/domain"], "role": "Prices and order states, without any input or output", "mayUse": []},
    {"id": "main", "paths": ["src/main.ts"], "role": "Puts the parts together and starts the server"}
  ],
  "external": [{"id": "PostgreSQL"}],
  "planned": [{"id": "invoices"}],
  "links": [["app", "PostgreSQL"], ["app", "invoices"]],
  "dangerousCases": [
    {"file": "src/app/cancel.ts", "what": "A shipped order can be cancelled", "noticed": false, "sourceHash": "0123456789abcdef"}
  ]
}
```

| Field | Meaning | When left out |
|---|---|---|
| `root` | Folder the map covers; the tests run there | the whole repository |
| `language` | `typescript` | `typescript` |
| `title`, `lang`, `labels` | Page title, its language code, and any text of the page under the keys of [labels.json](../../../scripts/labels.json) | English |
| `artifact` | URL of the published map | needed for a refresh |
| `tests` | Globs of the test files | `**/*.test.*`, `**/*.spec.*`, `**/__tests__/**` |
| `exclude` | Globs of files that are not source: test helpers, fixtures, generated code, tool settings | nothing |
| `test.setup` | Run once in the temporary copy, for example to install dependencies | nothing is run |
| `test.command` | Runs every test and writes a JUnit report to `{report}` | required |
| `test.timeLimitSeconds` | For one run of the tests, and again for all breakages together | 1200 |
| `modules[].id`, `paths`, `role` | Name shown on the disc, its folders or files, and its responsibility in one sentence | required |
| `modules[].design` | Sections of the design documents about it | |
| `modules[].mayUse` | Modules it may depend on; `*` matches any text, `[]` means none. Any other dependency is a red line | no direction declared |
| `external`, `planned` | Services outside the code; modules in the design that have no code yet | |
| `links` | Dashed lines known only from the design, as `[from, to]` | |
| `dangerousCases` | Cases really tried: the file, what must not happen, whether the tests noticed, and the hash `map.py hash <file>` printed then | |

## Dividing a repository

The map helps when a reader can say what each disc is for without opening it. That usually gives 5 to 15 modules, each with a responsibility that fits one sentence, every source file in exactly one. Where the repository already has dependency rules (a lint config, a chapter in the design), use their units and directions instead of inventing new ones. If a role needs "and", look at whether it is two modules; if two discs always change together, whether they are one.

Name a module by its real path, so that a reader can go from the disc to the folder.

## Test commands that write the report

| Runner | Command |
|---|---|
| node | `node --test --test-reporter=junit --test-reporter-destination={report} "**/*.test.ts"` |
| vitest | `npx vitest run --reporter=junit --outputFile={report}` |
| jest | `JEST_JUNIT_OUTPUT_FILE={report} JEST_JUNIT_ADD_FILE_ATTRIBUTE=true npx jest --reporters=jest-junit` (needs the package `jest-junit`) |

The tests run many times, once per breakage. Leave out tests that reach a real service.
