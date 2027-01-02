# Changelog

Changelog of the creative plugin (named docs up to 0.1.4). Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow `version` in plugin.json.

## [0.11.2] - 2027-01-02

### Fixed
- motion-video: `storyboard` no longer builds over an earlier version when a file in `feedback/` was deleted or renamed. The version number would go back, so it stops before changing anything and names the missing file (#281).

## [0.11.1] - 2027-01-02

### Fixed
- motion-video: the `render.mjs` commands quote the script's path, so they run when the plugin's path has a space or a `$` in it, as it can when the Claude desktop app loads the plugin (#279).

## [0.11.0] - 2026-12-28

### Added
- motion-video asks, for each cut of the cut sheet, which film or editing technique would make a viewer grasp or feel what the cut conveys, and writes the technique and the reason in the existing fields (`screen`, `motion`, `transition`). A cut stays plain when none helps. Screen recordings use the catalog in `references/screen-techniques.md` first (#265).

## [0.10.0] - 2026-12-25

### Added
- motion-video: screen-recording helpers in `scripts/runtime/screen.js`, available as `ctx.S` and importable from `video.js` as `/runtime/screen.js`. A time map for fast-forwarding idle stretches and cutting (output time ↔ recording time, rounded to whole frames, so the cut sheet shows the lengths the viewer sees); event and shot mapping into output time; a camera with keyframes (overview, rect, centre and zoom, or following the cursor) moving with ease-in-out or a spring; a framed window on a colour, gradient or image background; click ripples and, for recordings without a cursor, an optional redrawn, smoothed cursor with a press squeeze; spotlight and outline highlights; a key-combo overlay; and three transitions (crossfade, slide, pull-back) that keep each side's own recording time at a cut.
- motion-video: `references/screen-techniques.md`, a catalog of these techniques (when to use each, the values to tune, a video.js excerpt), presets that combine them, the `events.json` / `shots.json` input format, and how to add a technique.
- Tests for the time map, shot and event mapping, camera and cursor maths (`tests/test-screen.sh`).

## [0.9.0] - 2026-12-23

### Added
- motion-video looks at two or three published videos of the same kind in the browser before drafting (grammar only, nothing downloaded), notes what it took in `reference.md`, and compares its first rough pass with them (#254).
- motion-video has a new subagent that knows nothing of the making critique the frames after the self-review (even with items still under 8) and before the cut sheet goes to the human. It gets the brief, `brand.json` and the frames, each finding is checked against the frames, and findings and responses go in `critique.md`. Without a subagent the critique is reported as not done (#254).

### Changed
- motion-video builds a part another way when it still looks wrong after two fixes, instead of tuning it further; `self-review.md` no longer sends items to the human after 3 rounds. The hand-over names what is still weak and what could not be checked (#254).

## [0.8.1] - 2026-12-05

### Fixed
- On SQLite, the history server refuses `ATTACH DATABASE` and `VACUUM INTO`, which could create a SQLite file at any path (#165). Plain `VACUUM` is refused too, because it attaches a temporary database. Postgres is unchanged.
- With `route` saved as `sqlite` and no file at the SQLite path (moved or deleted), the history server stops and names `sqlite_path` instead of starting a new, empty history. Only first use, with no route saved, creates the file (#165).

## [0.8.0] - 2026-11-23

### Added
- Image history for image-generation-prompt: search earlier attempts before planning, record every attempt (whatever the route), and keep reference images as compact JPEG proxies with a role saying what may be reused.
- A bundled MCP server `history` (`execute_sql`, `apply_migrations`) and migrations for SQLite and Postgres. SQLite under the plugin data directory by default; `userConfig` `sqlite_path`, `database_url`, `route` (`sqlite`, `postgres` or `connector`, saved by Claude on first use) and `connector_id` / `connector_project_id` for a claude.ai connector. When the saved route's setting is missing the server stops instead of opening another store, and its errors never show `database_url` or its password. Uninstalling the plugin deletes the default history unless `--keep-data` is passed.
- `scripts/history.py proxy`: makes the proxy under the plugin data directory and prints the values to record.
- Tests (`tests/run-all.sh`, `tests/run-postgres.sh`).

### Changed
- The plugin now starts an MCP server, which needs [uv](https://docs.astral.sh/uv/). Without uv the `history` server fails to start; the rest of the plugin still works. The SQLite history downloads no packages; psycopg is fetched into uv's cache only when `database_url` is used, and Pillow on the first proxy.

## [0.7.0] - 2026-11-23

### Added
- image-generation-prompt proposes image assets when they would improve a page, app, deck, document or article (count, use, style, route, rough cost), generates only after the user approves, matches the style of earlier assets, and never leaves the Constraints section empty.
- `userConfig` `image_routes` and `video_routes`: the route ids to try, in order (`codex`, `gemini`, `openai`, `fal`). Empty means Claude asks.
- `references/routes.md`: how to call each route, save to an absolute path and check the saved file.

### Changed
- image-generation-prompt no longer defers the route priority to a separate rule file of the user's; it reads the routes from the plugin settings.

## [0.6.0] - 2026-11-21

### Removed
- The `diagram-frames` skill.

## [0.5.1] - 2026-11-20

### Changed
- motion-video names the project folder: the one the user names, else `motion-video/<slug>/` under the working directory; `brief.md`, `music-brief.md` and `verify.md` go directly in it (#83).

## [0.5.0] - 2026-11-18

### Removed
- The `design-lint` hook moved to the `lint` plugin. If you relied on it, install `lint` (`/plugin install lint@shibamasa-plugins`). The plugin no longer has hooks.

## [0.4.0] - 2026-11-17

### Added
- `diagram-frames` skill: read before drawing an architecture, flow, sequence or state diagram as markup or code. It declares in one line what a box stands for (components, process steps, actors or states), puts that in the caption or legend, checks every box against it, and splits the figure in two instead of mixing kinds.
- motion-video: `last_reviewed` / `review_after` frontmatter, the same review dates the plugin's other skills carry.

## [0.3.3] - 2026-10-13

### Removed
- motion-video: the eval set (`evals/`) is no longer shipped. The maintainers keep it locally; the skill no longer tells you to run `evals/run.sh`.

## [0.3.2] - 2026-10-12

### Fixed
- motion-video: the skill description is 996 characters (it was 1,287). claude.ai cuts a description at 1,024 characters when it syncs the plugin, so the end of the trigger list and the limits were lost there.

## [0.3.1] - 2026-10-11

### Fixed
- motion-video: `brief-template.md` calls the first cut sheet v1 (it said v0; `render.mjs` writes v1 first).

## [0.3.0] - 2026-10-11

### Changed
- Messages, skill bodies, references, comments and tests are now in English. Japanese stays only in the skill descriptions' trigger phrases, in data the features need (patterns that match Japanese text, fixtures for Japanese input) and in `README.ja.md`.

## [0.2.0] - 2026-10-11

### Changed
- **プラグインの名前を docs から creative に変えた。** 中身は画像・動画・DESIGN.md で、文書ではないため（`design` は公式の同名プラグインがあるので避けた）。docs を入れていたら外して creative を入れる。スキル名とフックは変えていない

## [0.1.4] - 2026-10-10

### Changed
- motion-video：eval の題材 example-intro とブランドの例（`references/brand.example.json`）を、架空の家具店の紹介・別系統のパレットと書体に差し替えた。シーンの構成と時刻は変えていない

## [0.1.3] - 2026-10-06

### Added
- motion-video: 絵コンテの主な出力をカット表 `cutsheet.html` にした（1行＝1カット・はじめ/おわりの2コマ・開始と尺を秒と拍で・検証欄・FB 欄・タイムライン帯）
- motion-video: カット表の FB 往復と版。`feedback/v<N>.json` を置いて storyboard を回すと版が進み、前の版を `out/storyboard/v<N>/` に残し、「v<N> の FB への対応」表と新旧の比較画像を出す。対応の書き漏れを警告する
- motion-video: 雑メモ入口（brief-template）、音楽ブリーフのひな形と `music.mjs` への対応表（references/music-brief.md）、技術検証の段、実写テクスチャの重ね方と素材の請求表、生成画像を素材として受け入れる手順
- motion-video: 自己採点に「ありがち度」と「緩急」を追加（9項目）
- motion-video: eval「cutsheet-feedback-v1-v2」

## [0.1.2] - 2026-10-06

### Added
- プラグインの README

### Changed
- plugin.json に `homepage`・`repository`・`keywords` を追加

## [0.1.1] - 2026-10-04

- 公開リポでの初版（`image-generation-prompt`・`motion-video`・`design-lint`）
