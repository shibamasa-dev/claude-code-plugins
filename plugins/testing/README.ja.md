# testing

[English](README.md) | 日本語

テストを設計して回すスキルとフック。

## 導入

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install testing@shibamasa-plugins
```

## スキル

| スキル | 使いどころ |
|---|---|
| `testcase-generator` | 仕様書・コード・PR から Gherkin 形式のテストケースを作る |
| `rule-test-check` | 設計書のルールを1つずつ一時コピーの中で壊し、テストが気づくかを確かめる。caught / partly / missed / no test などの判定と、穴ごとに足りないテストを報告する。判断の部分は捕まるのに、そこを呼ぶ入口（ルート・コマンド）をどのテストも読み込まないルールは別に数える |

- **rule-test-check** はリポのファイルを書き換えない。壊すのはシステムの一時ディレクトリに作ったコピーの中で、1つずつ順に走る（並行して動く matcher もロックで順番待ちになる）。最後に `rtc.py finish` が、始めに取ったチェックサムとリポを突き合わせる。何かを壊す前にテストのコマンドが2回続けて通る必要があり、不安定なテストはコマンドで外す。コマンドはコピーのルートで動くので、パスはリポからの相対で書く（リポ自身の絶対パスを含むコマンドは断られる）。リポの依存は先に入れておく。`package.json` に依存があるのに `node_modules` が無いとき（Yarn の Plug'n'Play は除く）、`uv.lock` があるのに `.venv`（`UV_PROJECT_ENVIRONMENT` を設定していればその場所）が無いとき、`start` は何も動かす前に止まり、打つコマンドを示す。テストが落ちても、壊したルールを確かめているテストでなければ（テストの順番で落ちただけなら）捕まえたとは数えない。レポートは作業時間と経過時間を分けて出し、ルール抽出役が迷った点を判断用に並べ、実行中に入ったコミット（`git pull` など）で変わったファイルを編集と分けて示す。大きな設計書を丸ごと回すと数十万トークンかかる。`start` が見積もりを出し、範囲（1モジュールだけ、must だけ）を絞れば大きく減る

## フック

| フック | いつ | 何をするか |
|---|---|---|
| testcase-lint | Edit・Write の後 | テストケースの成果物がスタイルガイドに沿っているか検証する |
| full-test-gate | セッション開始・Bash の前 | 全体テストを最後に通してからの変更量を知らせ、リリース等のコマンドを未検証の変更があれば止める |
| rule-extractor-guard | Read・Write・Edit・MultiEdit・NotebookEdit・Glob・Grep・Bash・WebFetch・WebSearch の前 | `rule-test-check` の `rule-extractor` エージェントに、その回の番号付き設計書を読むことと `rules.json` を書くことだけを許す。ほかのエージェントとメインのセッションは素通し |

- **full-test-gate** は既定ブランチに `.claude/full-test.json` があるプロジェクトだけで動く。ファイルは作業ツリーではなく `origin/<既定>` から読むので、ブランチが自分を判定するコマンドやゲートを書き換えられない。新しい設定や変えた設定は既定ブランチにマージし、ローカルの `origin/<既定>` を fetch してから効く（`origin` リモートが無いリポは作業ツリーを読む）。書式は [`hooks/full-test-gate.py`](hooks/full-test-gate.py) の冒頭。`python3 "${CLAUDE_PLUGIN_ROOT}/hooks/full-test-gate.py" run` で全体テストを走らせて通れば記録、`python3 "${CLAUDE_PLUGIN_ROOT}/hooks/full-test-gate.py" run --working-tree` でマージ前の作業ツリーの設定を試せる（記録はしない）、`python3 "${CLAUDE_PLUGIN_ROOT}/hooks/full-test-gate.py" status` で前回からの変更量を確認できる。フックの文面には、フルパスで `CLAUDE_PLUGIN_DATA=...` を前置きした `run` のコマンドが出る。そこから写して使い、`status` と `run --working-tree` にも同じ前置きを付ける。Bash にはこの変数が渡らないので、前置きの無いコマンドはフックとは別のディレクトリを読み書きし、stderr にそう出す

## エージェント

| エージェント | 何をするか |
|---|---|
| `rule-extractor` | `rule-test-check` のために設計書からルールを書き出す。設計書しか見ない（ツールは Read と Write だけで、rule-extractor-guard がさらに絞る）ので、コードのしていることをなぞったルールにならない |
| `rule-matcher` | ルールごとにコードとテストを探し、スキルの `rtc.py` で一時コピーの中で壊して判定を記録する |

どちらも `rule-test-check` が呼ぶ。

## 設定

### ファイルの置き場

| 何か | 置き場 | アンインストールで消えるか |
|---|---|---|
| full-test-gate の記録（プロジェクトごとの最後の全体テスト） | `${CLAUDE_PLUGIN_DATA}/full-test/`（`~/.claude/plugins/data/<プラグイン ID>/`） | 消える（最後の scope から外したとき。`--keep-data` を付ければ残る） |
| `FULL_TEST_STATE_DIR` を設定したとき、または `CLAUDE_PLUGIN_DATA` なしで動いたときの同じ記録 | そのディレクトリ、または `~/.claude/state/testing/full-test/` | 消えない |
| `origin` を引けなかった印 | `<git common dir>/full-test-gate-origin-miss` | 消えない |
| origin が最後に答えた既定ブランチと、そのときのコミット | `<git common dir>/full-test-gate-origin-head` | 消えない |
| `rule-test-check` の各回（ルール・壊した記録・判定・レポート） | `<リポ>/.context/testing/rule-test-check/<run-id>/`。`.git/info/exclude` で git から外す。一時コピーはシステムの一時ディレクトリに作り、`finish` が消す | 消えない |
| `testcase-generator` が読むプロジェクト固有の知識（観点・画面の用語・プレイブック・テスト方針） | プロジェクトの `.claude/knowledge/` | 消えない |
| `testcase-generator` のテストケース | リポに既にあるテストケースのファイルの隣、無ければ `docs/testcases/<テーマ>.md`。読むだけで残さないならセッションの scratchpad | 消えない |

```bash
claude plugin uninstall testing@shibamasa-plugins --keep-data
```

古い版から上げると、最初の実行で `~/.claude/state/full-test/` を新しい置き場に一度だけコピーし、古いディレクトリはバックアップとして残す。Bash には `CLAUDE_PLUGIN_DATA` が渡らないので、フックが示す `run` のコマンドは `CLAUDE_PLUGIN_DATA=...` で始まる。この前置きを外すと、フックが見ない場所に記録される。

## 制限

既定ブランチから設定を読むチェック（full-test-gate）が防ぐのは、ブランチの中身（コミットしたファイル・push したブランチ）で変えられるものまで。手元の git の設定と環境変数は信頼し、既定ブランチは `origin` のものを正とする。fork で作業する場合は `upstream` ではなく fork の既定ブランチになる。origin の既定ブランチが分からないとき（使える手元の `origin/HEAD` が無く、origin にも届かない）、チェックは動かず、その旨を出し、origin に聞き直すのは 1 時間以上あとになる。手元の `origin/HEAD` は、origin が認めたあと、それが指すブランチが動いていない間はネットワークに出ずに使う。fetch でそのブランチが動くと（たとえば既定ブランチの改名後に、古い名前でブランチが push されたとき）、次の呼び出しで origin に一度聞く。そのとき origin に届かないか、同じチェックのネットワーク処理が過去 1 時間以内に失敗していれば手元の答えを使い続けるので、origin が答えるまでは、古い既定ブランチの名前で push されたブランチが設定を与えうる。改名後に origin で消されたが prune されていない `origin/<古い既定>` は、動かない限り origin に聞き直さず、動くか `git fetch --prune` で消えるまで改名時点の設定を与え続ける。部分クローン（partial clone）で設定ファイルの中身が手元に無いときは 5 秒以内で取りにいき、失敗したら読めない扱いにして、取り直すのは 1 時間以上あとになる。プロジェクトの `.claude/settings.json` はプラグインを無効にでき（`enabledPlugins`）、セッションの環境変数も設定できる（`env`）。このファイルを変える PR は人が差分を見る必要がある。止められるのは managed settings だけ。

## 前提

macOS / Linux、`python3`、`git`。`rule-test-check` は、そのリポのテストのコマンドが使うツール一式も要る

## テスト

```bash
bash plugins/testing/tests/run-all.sh
```
