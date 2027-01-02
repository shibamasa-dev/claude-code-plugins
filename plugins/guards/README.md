# guards

English | [日本語](README.ja.md)

Hooks that stop Claude Code before it does something you can't undo.

## Install

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install guards@shibamasa-plugins
```

## Hooks

| Hook | When | What it does |
|---|---|---|
| bash-guard | Before Bash | Blocks recursive deletes of home or system directories, deleting an unmerged worktree (wherever it lives, including `.claude/worktrees` inside a repo), and pushing from a branch that is behind the default branch (asked from origin; falls back to the local `origin/HEAD`, then `main` / `master`). Deletes outside the safe area are allowed through macOS `trash`. Deleting a merged, clean worktree is allowed. Also blocks (gh-comments-guard) `gh issue view --comments` without `--json` (it prints nothing on an issue with no comments; only a command that starts with `gh` is checked, so `env gh ...` and other wrappers pass) and (pip-freeze-guard) `pip freeze` (empty in uv-made venvs; use `uv pip freeze`, adding `--python <path>` to target an environment other than the active one, or prefix `PIP_FREEZE_OK=1`) |
| bash-guard (publish-guard) | Before Bash, and before the GitHub connector's tools that write issue / PR text | Off until `publish_patterns` is set. Checks the text about to be published (title, body, body files, heredocs) against your private-value patterns. Denies a match headed for a public repo, naming the pattern number and the place but never the matched text. A private or internal repo passes silently; when the repo or its visibility can't be determined, the call passes with a note |
| repo-structure-guard | Before Write | Active only when a rules file exists. Blocks writes that break the repo layout rules (for example, a new `.md` directly under `docs/` or a script directly under `scripts/`) |
| git-freshness | After Bash, and after a merge through the GitHub connector | After a merge, fast-forwards (`--ff-only`) the PR's base branch if you have it checked out (the default branch if the base is unknown). Merges with `gh pr merge`, `git merge` and `gh api -X PUT …/pulls/<n>/merge` all count. If it can't, it only tells you; it never blocks. For connector merges, only when the local clone is the same repo |
| link-check | Stop (desktop app only) | When Claude's last reply links a file that the desktop app's file pane cannot open, stops it once and asks for a fix: a file that doesn't exist (for example one that is only on another branch, or a path relative to the wrong folder) or one outside the working directory, the added directories and the scratchpad. Only Markdown links `[label](path)` outside code count; URLs, `#…` anchors, a `#fragment` and a `:line` suffix are handled. With `link_check=observe` it only records the fire |

### When bash-guard cannot run

If bash-guard itself fails (it crashes, `python3` is missing, or it times out), the Bash command is blocked instead of running unchecked. When the cause affects every command, as with a missing `python3`, all Bash stops, in always-on sessions too. Claude sees `failed; blocking because onFailure is "block"` (`timed out; …` after a timeout), followed by the error. This needs Claude Code 2.1.295 or later. Edit and Write keep working, and so do the GitHub connector's tools.

To recover, fix what the error names (for example, install `python3`), or update the plugin from a terminal outside the session and restart the session:

```bash
claude plugin marketplace update shibamasa-plugins
claude plugin update guards@shibamasa-plugins
```

If no fixed version is out yet, turn the plugin off with `claude plugin disable guards@shibamasa-plugins` and restart the session. That turns off all of its hooks. If you installed the plugin at project or local scope, run these commands in that repo's folder.

## Configuration

Change settings with `/plugin configure guards@shibamasa-plugins` (or `/config`).

| Key | Default | Meaning |
|---|---|---|
| `worktree_dirs` | empty | Folders where you keep worktrees (comma-separated, e.g. `~/.worktrees`). Recursive deletes inside them are allowed, and paths whose merge state can't be determined (missing, or hidden behind a variable) are blocked. Even when empty, deleting an unmerged worktree is blocked anywhere |
| `publish_patterns` | empty | Turns publish-guard on. A JSON array of regexes on one line, for example `["acme-internal", "(?i)acme-[a-z]+-private"]`. Each is matched line by line against issue / PR text before it is published; write `(?i)` into a pattern to ignore case. Stored as a sensitive value (in your system's credential store, not `settings.json`). It does not appear in `/config`: set it with `/plugin configure guards@shibamasa-plugins`, or at install time with `--config 'publish_patterns=["acme-internal"]'`. A value that is not a JSON array disables the check with a note; an entry that is not a valid regex is skipped and named by its number |
| `link_check` | `enforce` | link-check mode. `enforce` stops Claude once per reply; `observe` only appends the fire (time, session ID, the targets) to a daily file in `${CLAUDE_PLUGIN_DATA}/link-check/` (`~/.claude/state/guards/link-check/` when the variable is unset), kept 30 days; `off` does nothing |

You can also pass values at install time: `claude plugin install guards@shibamasa-plugins --config worktree_dirs=~/.worktrees`. Hooks receive them as environment variables `CLAUDE_PLUGIN_OPTION_<KEY>` (e.g. `CLAUDE_PLUGIN_OPTION_WORKTREE_DIRS`).

### What publish-guard reads

- Commands: `gh issue create|edit|comment`, `gh pr create|edit|comment|review`, `gh issue|pr close|reopen` with `--comment`, `gh api` with a writing method (`-X POST|PATCH|PUT`, or implied by `-f` / `-F` / `--input`) on the issue, comment, pull request, review and review-comment endpoints under `repos/<owner>/<repo>/`, and `gh api graphql` (every field value)
- Text: `--title` / `-t`, `--body` / `-b`, the file of `--body-file` / `-F`, the `title` / `body` fields of `gh api` (also nested ones such as `comments[][body]`, `-F body=@file`, and every string in an `--input <file>` JSON body, decoded), every heredoc body in the same command, and files read by `$(cat <file>)` or `$(< file)`. File paths themselves are not checked
- Connector tools (matched by the end of the tool name, whatever the server is called): `issue_write`, `add_issue_comment`, `update_issue_comment`, `create_pull_request`, `update_pull_request`, `pull_request_review_write`, `add_comment_to_pending_review`, `add_reply_to_pull_request_comment`; their `title` and `body`, plus `labels` and issue field values
- Target repo, only looked up after a match: an issue / PR URL given as the argument, `-R` / `--repo`, the `repos/<owner>/<repo>/` path of `gh api`, `GH_REPO`, then the command directory's `gh-resolved` remote, or its only GitHub remote. Visibility is asked with `gh api --hostname github.com repos/<owner>/<repo>` (5 s) and cached in the plugin's data directory: `public` for 7 days, anything else for an hour. A repo made public after it was cached as private is therefore unprotected for up to an hour
- A body file that the same command writes before the `gh` call is not judged by its copy on disk when the write is one the hook recognises: `>`, `>>` (adds to the copy), `tee`, a heredoc, `cp`, `mv`, `install`, `sed -i`, `dd of=` (that copy is from before the command). The text is checked when the command spells it out (a heredoc, `echo` or `printf` arguments); otherwise the call passes with a note asking you to write the file in an earlier command

### Repo layout rules (repo-structure-guard)

The hook runs only when a rules file exists. It uses the first one found, in this order, and does nothing if none exists:

1. The environment variable `REPO_STRUCTURE_SPEC`. If set, only this is used; a path that doesn't exist disables the hook
2. `.claude/rules/repo-structure.md` on the default branch (`origin/<default>`) of the repo being written to. Commit it to share it with your team and cloud sessions; Claude also reads it as a rule. It is read from the default branch, not the working tree, so a new or changed rule takes effect once it is merged and your local `origin/<default>` is fetched; until then the next source applies. A repo without an `origin` remote reads the working tree
3. `~/.claude/rules/repo-structure.md` (all your repos)

Copy [`examples/repo-structure.md`](examples/repo-structure.md) to one of these and edit it. Only `<!-- guard:… -->` blocks are used for decisions.

### Where files go

The plugin writes two things, both in `${CLAUDE_PLUGIN_DATA}` (`~/.claude/plugins/data/<plugin id>/`): publish-guard's visibility cache `repo-visibility.json`, and, only with `link_check=observe`, link-check's daily records in `link-check/` (files older than 30 days are removed on the next record). Uninstalling the plugin from the last scope it is installed in deletes both, unless you pass `--keep-data`; nothing needed is lost, since the hook asks GitHub again. repo-structure-guard keeps two small files in each clone's git common dir, which uninstalling leaves: `repo-structure-guard-origin-miss` (its mtime is the last failed `origin` attempt) and `repo-structure-guard-origin-head` (origin's last answer: the default branch and its commit then).

## Merges

guards doesn't gate merges. Merge conditions (reviews done, a `## Result` section on the issue the PR closes) belong to the workflow plugin's `dev-flow` skill and `dev-flow-gate` hook. With guards alone, merges aren't stopped.

## Limitations

guards is a safety net against Claude's mistakes, not a sandbox against malicious commands. Commands built in ways the hooks can't parse may get through.

The checks that read their config from the default branch (repo-structure-guard) defend against what a branch's content can change (committed files, pushed branches). They trust the local git configuration and environment, and origin's default branch is the authority: in a fork workflow that is the fork, not `upstream`. When origin's default branch cannot be determined (no usable local `origin/HEAD` and origin unreachable), the check does not run, says so, and asks origin again no sooner than an hour later. The local `origin/HEAD` is used without a network call while origin has confirmed it and the branch it names has not moved since; once a fetch moves that branch (for example a branch pushed under the old default's name after a rename), the next call asks origin once. If origin cannot be reached then, or the same check's network attempt failed within the past hour, the local answer is kept, so until origin answers a branch pushed under the old default's name can still supply the config. An `origin/<old default>` that never moves (deleted on origin after a rename but not pruned) is not re-asked about and keeps supplying the config as it was at the rename until it moves or `git fetch --prune` removes it. In a partial clone, a config file whose content is not local is fetched with a 5-second limit; after a failure the check reports it as unreadable and fetches again no sooner than an hour later. A project `.claude/settings.json` can disable a plugin (`enabledPlugins`) and set environment variables for the session (`env`), so a PR that changes that file needs a human look at the diff; only managed settings can prevent it.

publish-guard catches a private value typed into the text of a command, not one that only appears when the command runs. It does not see:

- Text produced at run time: a variable set in an earlier call, `$(python …)`, `jq`, `printf` escapes, base64
- A body piped in from another program (`… | gh issue create --body-file -`); the call passes with a note that the text was not checked
- `curl` to the API, and other commands that publish (`gh release`, `gh gist`, `gh repo edit --description`, wikis, discussions, commit messages), `gh pr create --fill` (commit text) and `--web`
- Connectors whose tool names differ from the list above
- Look-alike characters (full-width letters, homoglyphs), and a value in a different case when the pattern has no `(?i)`
- `gh` flags written between `gh` and the command group (`gh -R owner/repo issue create`), short flags bundled with others, and a repo set earlier with `export GH_REPO=…` (only `GH_REPO=… gh …` on the command itself is read)
- Here-strings (`<<<`) and a body redirected from a file (`--body-file - < file`)
- Where a `gh api graphql` call writes (it names its target by node id), and which repo `gh` picks in a directory with several GitHub remotes and none marked as the default: a match there passes with a note

Anything it cannot determine (the repo, its visibility, a file) is allowed with a note, not blocked. A CI scan of the published text is the backstop.

Also worth knowing:

- Every heredoc and `$(cat file)` in a command that also runs a publishing `gh` call counts as text to be published, even when it feeds something else. If that blocks a command, split it in two
- A write to a body file counts as done wherever it sits in the command: one the shell skips (`false && echo … > f`) hides the copy on disk from the check, and one that comes after the `gh` call is checked as if `gh` could read it. Write body files in an earlier command
- When an `echo` / `printf` command has quotes, all of its words count as the text it writes, the target file's name included
- Any other way of writing the body file in the same command (a script or program that takes the path, `python -c`, `ln`, `rsync`, `curl -o`, a redirect inside a function or `eval`) is not seen: the copy on disk from before the command is judged
- A repo whose own `owner/name` matches a pattern has that name in the deny or note text (the name is on the command line already)
- Your patterns run as written, with no time limit. A pattern that backtracks badly can stall the hook until it times out (10 minutes by default); a Bash command is then blocked, and a connector call goes through unchecked. Keep patterns simple (plain names, short alternations)
- A failed visibility lookup is remembered for an hour; during that hour matches headed for that repo pass with a note
- The visibility cache (`repo-visibility.json` in the plugin's data directory) holds the names of the repos that had a match, private ones included, in plain text
- A `publish_patterns` value that is not valid JSON is reported only when a publishing command runs
- With the guard off, the hook still starts before each GitHub connector write call (a few tens of milliseconds) and does nothing

link-check:

- The added directories are not part of the Stop hook input; link-check reads them from the session transcript's `environment` entry, which is not a documented format. When that entry (or the scratchpad path) is missing, a linked file that exists outside the working directory passes, and only missing files fire
- Only the final reply of a turn is checked (the Stop input carries no earlier text), and only Markdown links; a bare path in backticks is not checked
- It checks whether the file exists, not whether the link is the one you meant
- It runs only when `CLAUDE_CODE_ENTRYPOINT` is `claude-desktop`; a `claude -p` run started from a desktop session inherits that value and is checked too

## Requirements

macOS or Linux, `python3`, `git`, `gh`. Claude Code 2.1.295 or later for blocking Bash when bash-guard cannot run

## Tests

```bash
bash plugins/guards/tests/run-all.sh
```
