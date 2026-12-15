# Changelog

Changes to the codex-bridge plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are the `version` in plugin.json.

## [0.1.0] - 2026-12-15

### Added
- An MCP server (`codex`) over the Codex App Server, standard library only, with four tools: `codex_ask` (a GPT turn in a Codex thread, continued with `thread_id`), `codex_list_apps`, `codex_list_tools` and `codex_call_tool` (OpenAI's own connector tools, run without a GPT turn)
- Direct calls reach only connectors whose ID starts with `connector_openai_` and whose provider is OpenAI. When the App Server reports no provider, the author in the matching installed Codex plugin decides
- `codex_list_tools` marks arguments that need an uploaded file as `fileArguments`, and `codex_call_tool` refuses a local path there and names the route that works
- `userConfig`: `codex_path`, `model`, `exclude_connectors`
