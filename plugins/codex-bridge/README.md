# codex-bridge

English | [日本語](README.ja.md)

An MCP server that gives Claude two ways into your signed-in Codex CLI: ask GPT, or run OpenAI's own connector tools without GPT in between.

## Install

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install codex-bridge@shibamasa-plugins
```

Sign in to the Codex CLI with ChatGPT first (`codex login`). The plugin uses that sign-in; it has no API key of its own and never reads the credentials.

## The two modes

```text
Claude ─ codex_ask ───────────────> Codex App Server ─> GPT turn ─> answer       (agent mode)
Claude ─ codex_call_tool ─────────> Codex App Server ─> connector tool ─> result  (direct mode, no GPT turn)
```

Each mode starts its own `codex app-server` process on first use and keeps it until the session ends.

| Tool | What it does |
|---|---|
| `codex_ask` | Sends `prompt` to GPT in Codex and returns `thread_id`, `cwd`, `ephemeral` and `response`. Pass the `thread_id` back to continue; without it, every call is a new conversation. Codex's own skills, plugins and config apply; name a skill in the prompt to use it |
| `codex_list_apps` | Lists the OpenAI connectors your account sees, with access and enabled flags |
| `codex_list_tools` | Lists the tools that can be run directly. `connectorId` narrows the list, `schemas: true` adds descriptions and input schemas, `refresh: true` bypasses Codex's app cache |
| `codex_call_tool` | Runs one of those tools and returns its text, images and audio as they are |

`codex_ask` options:

| Argument | When omitted |
|---|---|
| `thread_id` | a new conversation |
| `cwd` | new conversation: a fresh directory in the OS temp area. Continued: the directory it used before. Otherwise an existing absolute path, or `temp` for a fresh one |
| `sandbox` | `read-only`, on every call. Pass `workspace-write` each time Codex should edit files in `cwd` |
| `ephemeral` | new conversation: `false`, Codex keeps it in its history. `true` keeps it in memory only. Continued: what it started with, which cannot be changed |
| `model`, `reasoning_effort` | your Codex defaults (`model` can be set in the plugin options) |

## Looking at a video

A direct call cannot upload a local file: Codex uploads files only inside a GPT turn. So a local video takes one short GPT turn, and everything after it is direct:

1. `codex_ask`: "Call Video Understanding's `get_metadata` once with this absolute path and return the JSON as is". It returns a `source_ref`
2. `codex_call_tool` with `video_understanding.video_view` and that `source_ref`: the frames come back as images, with their timestamps, and Claude looks at them itself

Asking Claude to "look at this video through codex-bridge" is enough: the server's instructions tell it to look for itself instead of taking GPT's description. Audio comes back as a WAV file that Claude Code saves to disk. Claude cannot listen to it, so use a transcription tool for speech.

## What is sent to OpenAI

- Everything in a `codex_ask` prompt, and whatever Codex reads while answering, under your ChatGPT account and its data settings
- Files: when Codex calls a tool that takes a file, it uploads the file to OpenAI's storage. `sandbox: read-only` does not prevent this, nor any other outside effect of a connector
- The arguments of every `codex_call_tool` call, which go to OpenAI's connector service

A `codex_ask` turn uses your plan's Codex usage like any other Codex turn. Whether direct calls count toward a limit was not checked.

## What direct mode can reach

A connector is offered only when its ID starts with `connector_openai_`, its provider is OpenAI, and your account has it accessible and enabled. Third-party connectors and the MCP servers in your Codex config are never offered. The check runs again before every call. When the App Server names no provider, the author in the matching plugin that Codex itself installed (`plugins/cache/openai-curated-remote` under `CODEX_HOME`) decides; a connector whose provider stays unknown is left out and counted in `missingDeveloperCount`. This trusts your local Codex installation; it is not a signature check.

Tools are found at run time, so the list follows your account and changes when OpenAI changes it.

> [!WARNING]
> Some of these tools change things: they can trash or share pages, delete a pet, uninstall an app or change its permissions. Claude Code's permission for `codex_call_tool` covers all of them at once, so don't allow it permanently. Hide connectors you don't need with `exclude_connectors`. The bridge answers no approval request from Codex; those calls fail.

## Configuration

| Key | Default | Meaning |
|---|---|---|
| `codex_path` | empty (`codex` on the PATH) | Path of the `codex` command, for when Claude Code was started without your shell's PATH |
| `model` | empty (your Codex default) | Model for new `codex_ask` conversations that name none |
| `exclude_connectors` | empty | Comma-separated connector IDs to hide from direct mode, for example `connector_openai_plugin_management`. Does not limit `codex_ask` |

Set them in `/plugin`, or with `echo '{"model":"<model>"}' | claude plugin configure codex-bridge@shibamasa-plugins --values-stdin`, then run `/reload-plugins`.

### Where files go

| What | Where |
|---|---|
| `direct/discovery.sqlite3`: the IDs and names of connectors and tools seen so far and when, so new ones can be reported once as `discovery.firstSeen`. No arguments or results | the plugin data directory (`~/.claude/plugins/data/<plugin id>/`) |
| Working directories of new conversations (`codex-bridge-*`) | the OS temp area. Not removed by the plugin, because a later call may continue the conversation there |
| Conversations | Codex's own history (under `CODEX_HOME`, usually `~/.codex`), unless `ephemeral` is true |
| Uploaded files | OpenAI's storage. The plugin cannot delete them |

Uninstalling the plugin from the last scope it is installed in deletes the plugin data directory, unless you pass `--keep-data`. Losing it only resets what counts as new. The other three stay.

## How it differs from OpenAI's codex plugin

OpenAI's own `codex` plugin for Claude Code (compared at 1.0.6) is built around coding work: slash commands for Codex reviews, a subagent that hands a task to Codex, background jobs, moving a session to Codex and an optional review gate. This plugin has none of that. It adds plain MCP tools that Claude calls in the middle of its own work, conversations addressed by `thread_id`, and direct calls to OpenAI's connector tools, which the `codex` plugin does not offer. They can be installed side by side.

## Limitations

- **The interface may change.** The [App Server documentation](https://developers.openai.com/codex/app-server) describes the methods used here, and Codex 0.177.4 lists them in its protocol schema without the experimental flag. OpenAI recommends the App Server for deep integrations and makes no promise of stability for the protocol as a whole. The connector server's name (`codex_apps`), the connector IDs, the file-argument marker and the layout of Codex's plugin cache are not documented; a Codex update can break direct mode
- **What was tried.** Checked on macOS with Codex CLI 0.177.4: `codex_ask` with new, continued and separate conversations, both listings, and the four Video Understanding tools on a generated 8-second clip. Tools of the other connectors (ChatGPT Space, Pets, Plugin Management, Capture) were listed but not run. `workspace-write` was checked by creating one file. Linux, long videos and how long a `source_ref` stays valid were not checked
- The first direct call of a session can take about 40 seconds while Codex loads its app directory. Direct calls stop after 120 seconds, a `codex_ask` after 30 minutes
- Calls in the same mode run one at a time. Interrupting Claude does not stop a GPT turn that has started
- When the connection drops during a direct call, the plugin does not retry it. Check whether it took effect before calling again
- `codex_list_tools` with `schemas: true` and no `connectorId` can exceed Claude Code's output limit; filter by connector

## Requirements

- macOS or Linux, `python3` 3.9 or later (standard library only)
- The [Codex CLI](https://github.com/openai/codex), signed in with ChatGPT. Which connectors exist depends on the account

## Tests

```bash
bash plugins/codex-bridge/tests/run-all.sh    # against a fake App Server; no Codex needed
bash plugins/codex-bridge/tests/run-live.sh   # against the installed Codex CLI in throwaway homes; no sign-in or GPT answer. CI does not run it
```
