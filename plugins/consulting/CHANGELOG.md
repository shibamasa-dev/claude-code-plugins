# Changelog

Changes to the consulting plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are the `version` in plugin.json.

## [0.1.0] - 2026-12-26

### Added
- `enterprise-map`: maps a company or a group of departments as seven linked tables (functions, steps, systems, hand-overs, data, problems, target and migration), one item per row, each row with its source and whether it is confirmed, inferred or not known. APQC and SCOR serve as a check for gaps, from the original when it can be used and otherwise from memory, marked as such. No classification table is shipped
- A log of cases the skill does not cover yet (`gaplog.py`), which keeps a date, a kind and a general name, and nothing about a client
