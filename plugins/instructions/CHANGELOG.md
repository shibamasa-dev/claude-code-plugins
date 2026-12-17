# Changelog

Changes to the instructions plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are plugin.json's `version`.

## [0.2.0] - 2026-12-17

### Added
- `instructions/living-artifacts.md`: Claude proposes, without being asked, an Artifact page for what a project keeps looking at, builds it after a yes, shows its last refresh on it, and offers to keep a useful one-off page's format as a skill.

## [0.1.0] - 2026-10-12

### Added
- A mod that adds the bundled instruction files to Claude Code's instruction files on `prompt.context`, as `user` files placed after `~/.claude/CLAUDE.md` and its rules.
- `instructions/communication.md`: reply language and tone, and how to link files the user has to look at.
