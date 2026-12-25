# claude-code-plugins-public

`GEMINI.md` points Gemini-based tools at this file; keep the rules here, not there.

## References for building plugins and MCP servers

Verify spec questions against the official docs. The official plugin-dev skill (checked at v0.1.2) is outdated: it doesn't cover `userConfig`, `mcp_tool` hooks or `.mcpb`, mentions `${CLAUDE_PLUGIN_DATA}` only in its MCP server reference, and still suggests the old `.claude/<plugin>.local.md` settings files, so use it only as a skeleton. The mcp-builder skill reads the MCP spec but not Claude-side features such as MCP Apps.

1. Plugins: https://code.claude.com/docs/en/plugins-reference (plugin.json, `userConfig`, environment variables)
2. Hooks: https://code.claude.com/docs/en/hooks (`mcp_tool` hooks and more)
3. Settings: https://code.claude.com/docs/en/settings-reference (`pluginConfigs` and more)
4. Latest Claude Code changes: https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md
5. MCP spec: https://modelcontextprotocol.io/specification/latest and https://blog.modelcontextprotocol.io
6. MCP connector in the API: https://platform.claude.com/docs/en/agents-and-tools/mcp-connector

Never write internal company values in this repo (organization-wide values are injected by the organization's own plugin). Take per-user values through `userConfig` and reference them as `${user_config.KEY}`.

## Language

This is a public repo for users worldwide, so English is the base language.

- Write in English: skill bodies and `references/`, hook and script messages, comments, tests, commands, `plugin.json` / `marketplace.json` descriptions and `userConfig` titles, new CHANGELOG entries, issue and PR templates, commit messages and PR titles
- Japanese goes only in `README.ja.md`. Nothing else gets a translation; Claude replies in the user's language anyway
- Exceptions where Japanese stays:
  - Skill `description` frontmatter: English first, then the Japanese trigger phrases (for example 「閉じたい」「残件確認して」). Triggering matches the language of the user's prompt, so dropping them breaks Japanese prompts
  - Data the feature needs: regexes or keywords that match Japanese text, fixtures and eval prompts that represent Japanese input, detectors that still accept an older Japanese marker
  - CHANGELOG entries written before the switch to English (don't rewrite history)
- Where a skill says which language to answer in, say "the user's language", not a fixed language
- CI enforces this on PRs: `check-repo.py --base` fails on Hiragana / Katakana in added lines outside quotes. Allowed without changes: `README.ja.md`, `tests/`, `evals/`, `fixtures/`, SKILL.md frontmatter, and quoted text (`code`, 「quotes」, '...', "..."). Japanese data that can't be quoted (a plain list of Japanese keywords) gets `ja-ok` on the line. Lines inside a `<!-- lint:TAG -->` … `<!-- /lint:TAG -->` block are data a hook reads line by line, so they are exempt and take neither quotes nor `ja-ok`. Run it locally before pushing: `python3 .github/scripts/check-repo.py --base origin/main`

## READMEs

The layout follows Anthropic's plugin repos (anthropics/claude-plugins-official, anthropics/claude-code `plugins/`, anthropics/knowledge-work-plugins): one README at the root and one per plugin, no separate docs tree.

- Place: `README.md` at the root and in every `plugins/<name>/`, each with a `README.ja.md` next to it
- Line 3 of both files is the language switcher: `English | [日本語](README.ja.md)` in README.md, `[English](README.md) | 日本語` in README.ja.md. Links inside README.ja.md point to other `README.ja.md` files
- Change both files in the same PR, with the same sections in the same order
- Root README sections: title, switcher, badges, one-line purpose, a trust note (plugins run code on your machine), Install (`/plugin marketplace add` → `/plugin install`), Plugins table (name → what it does, linked to the plugin README), Language, Requirements, Contributing, License. Keep a migration section only while a rename is recent
- Plugin README sections, roughly in this order, omitting ones that don't apply: title, switcher, one-line summary, Install, Skills (skill / use it for), Hooks (hook / when / what it does), Mods, Commands, Configuration (`userConfig` keys: key / default / meaning, plus per-repo overrides), Limitations, Requirements, Tests
- Describe the current behavior only. Version history and reasons for past changes go in CHANGELOG.md
- `.github/scripts/check-repo.py` enforces the pair, the switcher links and the absence of kana in `README.md`

## Tests and versions

Run what CI runs (the full list is in [CONTRIBUTING.md](CONTRIBUTING.md#before-opening-a-pr)): `python3 .github/scripts/check-repo.py --base origin/main`, `bash .github/scripts/check-version-bump.sh origin/main`, `claude plugin validate --strict .`, and `bash plugins/<name>/tests/run-all.sh` for each plugin you touched (mod tests: `claude plugin test plugins/<name>`).

Bump a plugin's `version` in `plugin.json` (with a matching CHANGELOG heading) when you change anything under `plugins/<name>/` other than README, CHANGELOG or `tests/`. See [CONTRIBUTING.md](CONTRIBUTING.md#versions-and-changelog).

## PR reviews

review-heavy: coderabbit, codex

## Plugins that persist state

Who installs a plugin decides where its data lives (SQLite, Postgres, Supabase) and how it is reached (a direct connection or a claude.ai connector). Build for that instead of hard-coding one store.

1. Store: SQLite under `${CLAUDE_PLUGIN_DATA}` by default, so the plugin works with no setup. `sqlite_path` moves it; `database_url` (a `sensitive` `userConfig` option) connects to Postgres or Supabase directly. Say in the README that uninstalling the plugin from the last place it is installed deletes `${CLAUDE_PLUGIN_DATA}`, and a SQLite database inside it, unless `--keep-data` is passed. A database at `sqlite_path` outside that directory, or behind `database_url`, is not touched.
2. Route: a direct connection or a connector. Decide once, on first use, and have Claude save the result in `userConfig`. When the saved route is unavailable, stop and tell the user; never fall back to another store, or the data splits across two places. Find a connector by what it can do (runs SQL), not by tool name, because the server part of the name differs per user, and save its ID and any `project_id` it needs. Supabase's `execute_sql` takes only a query string, with no separate parameters.
3. Runner for a direct connection: an MCP server bundled with the plugin, limited to running SQL, applying migrations and the normalization functions. Claude Code substitutes a `sensitive` value into MCP and LSP server config and exec-form hook `args`, and exports it to hooks as `CLAUDE_PLUGIN_OPTION_<KEY>`, but skill content gets a placeholder and commands Claude runs through Bash get nothing. Of those, the MCP server's `env` is where this repo passes it.
4. SQL: Claude writes it. The plugin ships the schema and registration examples. Stick to SQL that runs on both SQLite and Postgres (`INSERT ... ON CONFLICT DO UPDATE`, `TEXT` / `INTEGER`, timestamps stored as text). Store JSON as `TEXT` with a `json_valid()` check in SQLite and as `jsonb` in Postgres, so `attrs ->> 'key'` works on both (a Postgres `text` column would need a cast first). `->>` needs SQLite 3.38 or later; say so in the README. It returns `text` in Postgres but a native number or boolean in SQLite, so cast before comparing or doing arithmetic: `CAST(attrs ->> 'pack_qty' AS INTEGER) > 50`.
5. Rules that must hold on every write live in the schema (constraints, generated columns, triggers), so they hold whoever writes the SQL. Only a rule the schema can't express on both databases becomes a small function, such as NFKC normalization (SQLite has no `normalize()`). Don't call such a function from a SQLite generated column: other clients that lack the function (DB Browser and the like) can no longer read the table. Fill the column from a trigger instead.
6. Schema changes apply automatically and idempotently. Never ask the user to run an `ALTER` by hand. Over a connector, send DDL through the connector's migration tool (Supabase: `apply_migration`).
7. Extension points: every table has a stable primary key and an `updated_at` that the schema maintains (a default on insert, a trigger on update), because Claude's own `UPDATE` may leave it out. Trigger syntax differs between SQLite and Postgres, so the migrations ship one per database. Optional features such as vector search add no columns to the plugin's schema; whoever wants one adds their own column or table and a hook (for example `PostToolUse` matched to the tools that touch the database) and finds rows to refresh by comparing each row's `updated_at` with the value it recorded for that row when it last processed it. Don't keep a single `updated_at > cursor` watermark: writes that share a timestamp (SQLite's second-resolution `CURRENT_TIMESTAMP`, or every write in one Postgres transaction) slip past it.

## Plugins that learn patterns later

A new plugin whose skill will meet cases its references or skill do not cover yet (a document type, a procedure, a site) ships a loop for them, so they reach the plugin instead of staying in one user's session:

1. Record: when the skill meets such a case, it logs it mechanically under the plugin's data directory (see "Where plugins write"), with only the fields needed to recognize the case again, never the user's content or names.
2. Count: a command prints the open cases per kind and name, and says when one reaches a threshold.
3. Promote: the count surfaces candidates; it does not decide. Repeats from one client may be that client's rule, and one serious case may qualify on its own. Claude offers at the end of the work or when the user asks for a review, never at the start of a new piece of work, and promotes only on the user's yes, to the scope the user picks:
   - this project: the project's own file
   - all of the user's projects: a user-level file the plugin defines, placed as "the user's own documents" in "Where plugins write", so uninstalling leaves it
   - every user: this repo's references or skills through a PR, with private names removed and the diff itself read for anything else that identifies the user or a client (a quoted phrase, a detail of the case), not just the names deleted

   Promoted entries stop counting.

Existing plugins are not retrofitted. Examples: `workflow`'s runbook hook (raw steps logged by a hook, a nag at Stop, `promote` into a skill) and `writing`'s gap log (`doccheck.py approve` logs `other (<name>)`, `gaps` counts, `gap done --to <project|user|public>` marks promoted; it offers after the final report, to the project's guide, the user's guide or a PR).

## Plugins that call other skills

A plugin here must work with only this marketplace's public plugins installed. The author's own runs don't show that, because the author's machine has other skills too.

1. A step that uses another skill names where it comes from (a plugin in this marketplace), or says it is optional.
2. The step says what happens when that skill is missing: a minimal check the plugin does itself, or an explicit "not checked" in its report. Never a silent pass.
3. A plugin whose flow calls other skills keeps one eval or test run with only public plugins installed.

Example: `writing`'s doc-flow review step used to call a document-structure review skill that was not published, so for public users that layer always reported "not checked" and the author's runs never showed it. The review skill now ships in the plugin as `doc-review`; the sentence layer it hands to `natural-japanese` says "not checked" with the install commands when that plugin is missing.

## Where plugins write

Every file a skill, hook or command produces goes to one of these places. A skill never says "save it somewhere": it names the destination.

| Kind of output | Goes to |
|---|---|
| Hook or session state the user never opens | `${CLAUDE_PLUGIN_DATA}/<feature>/`, or `~/.claude/state/<plugin>/<feature>/` when the variable is unset. The hook garbage-collects it |
| Data the user keeps (a database, photos) | `${CLAUDE_PLUGIN_DATA}` by default, movable with a `userConfig` key. The README says uninstalling deletes it |
| The user's own documents (runbooks) | where the user keeps them (`~/.claude/runbooks/`), not plugin data, so uninstalling leaves them |
| Deliverables meant to be committed | a fixed path in the repo, named in the skill |
| Reports and logs not committed, read again later (doctor reports, review results, plans, debug logs) | `.context/<plugin>/` in the repo. Whatever writes there first adds `.context/` to `.git/info/exclude` (`git rev-parse --git-path info/exclude`), never to the tracked `.gitignore` |
| Reports and intermediate files used once | the session scratchpad |
| Temporary files of a script | the session scratchpad (`scratchpad_dir` in hook input) or `tempfile`, removed by whoever made them |

`${CLAUDE_PLUGIN_DATA}` is `~/.claude/plugins/data/<id>/`, kept across updates and deleted when the plugin is uninstalled from the last place it is installed, unless `--keep-data` is passed. Hooks and MCP servers get it in their environment; commands Claude runs through Bash do not, and may even carry another plugin's value. So:

- A script that also runs from Bash uses the variable only when its directory is the plugin's own (`<plugin>-<marketplace>` or `<plugin>-inline`).
- A command a hook prints for Claude to run puts `CLAUDE_PLUGIN_DATA=<value>` in front of it, shell-quoted (`shlex.quote`); a command in a SKILL.md body writes `CLAUDE_PLUGIN_DATA='${CLAUDE_PLUGIN_DATA}'`, which Claude Code substitutes when it loads the skill (single quotes, so a `$` in the path is not expanded again) (files under `references/` are read, not loaded, so they point at the SKILL.md command instead).
- Each plugin README's Configuration section lists where its files go and what uninstalling removes.

## Secrets a plugin reads

A plugin must run without an interactive prompt (Touch ID, a password, an approval dialog) on each command; a one-time prompt during setup is fine. A secret a script reads on every run comes from a non-interactive source:

- By default, a file under `${CLAUDE_PLUGIN_DATA}` with mode 0600.
- 1Password only through a service account, whose token sits in an environment variable the user names in `userConfig`. The script passes the token only to the `op` subprocess; never set `OP_SERVICE_ACCOUNT_TOKEN` globally.

`sensitive` `userConfig` values do not reach commands Claude runs through Bash, so such scripts take the variable's name, not the secret.

## Before changing a shared skill or hook

Skills and hooks here run in many repos. Check these before proposing a change.

1. Who runs it: a rule that comes from this repo's own habits (for example bumping a version file in every PR) does not go into a skill body.
2. Default vs. override: keep the default. A repo-specific need becomes a line in that repo's CLAUDE.md or a `userConfig` option. An option that loosens a check is off by default and affects only the repo that sets it.
3. Tool or usage: before changing code, check whether the cause is how the tool is used (how many, how often, in what order).
4. What is already configured: before proposing a new mechanism, check existing settings (`userConfig`, repo settings, a service's web console). Ask the owner about settings you cannot see.
5. Size the effect: bring the result of replaying the proposal on recent real data (how many cases change). When the case has no real data yet, say so and show what you checked instead.
