# Changelog

Changes to the module-map plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are the `version` in plugin.json.

## [0.1.0] - 2026-12-17

### Added
- The `module-map` skill: divides a repository into modules with the user, builds the map and refreshes it
- `scripts/map.py`: reads the default branch at a commit, measures how many deliberate breakages the tests notice in a temporary copy, and writes the page. TypeScript first, with the language-specific reader kept apart
- `hooks/refresh.py`: asks once for a refresh after a PR was merged in the session, and says at the start of a session how many merges the map is behind
- `userConfig`: `config_path`
