# workflow

[English](README.md) | 日本語

依頼からマージまでの開発フロー（PR のレビューの振り分けと待ち方を含む）と、issue とセッションの運用を型にするスキルとフック。テスト設計は [testing](../testing/README.ja.md)、リポの立ち上げは [repo-setup](../repo-setup/README.ja.md) に分けた。

0.3.0 で review プラグインをここに統合した（`pr-review-triage` スキル・`dev-process` コマンド・review の userConfig）。review を入れていたら外して、設定を下の「設定（userConfig）」のキーに入れ直す。

## 導入

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install workflow@shibamasa-plugins
```

## スキル

| スキル | 使いどころ |
|---|---|
| `dev-flow` | 開発フローの入口。issue の対応も口頭の依頼も、構造変更の判定とアーキレビュー → 実装と自己レビュー → PR → レビュー待ち → `## Result` → マージまでの順番と約束を持つ。レビューの段は `pr-review-triage` に任せる。自動マージはリポの `.claude/dev-flow.json` で有効にする |
| `pr-review-triage` | PR を出した直後や push の後に、差分の重さでレビューの頼み先を振り分ける。軽い PR（文書だけ・200 行以内）は `review_light` に従う。既定の `claude` なら Claude がレビューして PR 本文に書き、CI だけ待つ。ツールの id を書けば（`claude` と並べたときも）そのツールの結果も待つ。重い PR はレビューツール（CodeRabbit・Codex など）にコネクタで頼み（ツールの自動レビューを ON にしたリポでは頼まずに、軽い PR だけ `review:light` ラベルで自動レビューから外す）、結果を待って評価・対応する。対応表には重大度の列（Important / Nit / Pre-existing）を持つ。再レビューを頼むかの判断と依頼もここで、頼まないときは修正コミットの差分を読み直し、確認したコミットを PR 本文に残す |
| `issue-ops` | issue の起票から close までの規約（本文の書き方、close 前の結果の書き戻し）。本文が古くなっていそうな open issue を挙げる読み取り専用の検査 `scripts/stale_body_check.py` を同梱する（1 行目の年度・回次がタイトルと違う、または「時点」の日付が 60 日より古い） |
| `session-wrap` | セッションを閉じる前の残件確認と、次回への引き継ぎ |
| `context-diet` | セッション開始時に毎回積まれるコンテキストを実測して減らす。ルールを見直すきっかけ（モデルの世代交代・ミスの再発・矛盾）と、そのとき使うコマンドも示す |
| `weekly-orchestrator-base` | リポジトリごとに 1 つ置く長寿命のオーケストレータセッション（タイトルが `🎯 <リポ名>` で始まり、ピン留めして毎日使う）の土台。週単位で「計画 → 委譲 → 確認 → 締め」を回し、PR になる作業は子セッションへ、読むだけの調査・検証は subagent へ出す。状態はサイクル issue に置くので、手動の `/clear` で何も失わない。専用のオーケストレータスキルが無いリポ向けの既定（週単位のサイクル・issue のタイトル）も持つ。状況を集めるスクリプト（`survey.py`）と、サイクル issue のタイトル・週・本文を計算するスクリプト（`cycle.py`）を同梱し、値はリポの `.claude/weekly-orchestrator.json` から読む |
| `weekly-orchestrator-setup` | リポにオーケストレータを 1 回だけ用意する。サイクルの設定を聞いて `.claude/weekly-orchestrator.json` を書き、プロジェクト用オーケストレータスキルの雛形・週次のサイクル issue を起票する GitHub Actions workflow・`AGENTS.md` か `CLAUDE.md` の 3 行の「Weekly plan」節を置く |
| `choice-board` | 10 個以上の項目それぞれについて決める必要があるとき、チャットではなくボードのページに出す。1 項目 1 行で、選択肢（推奨に印）とメモを並べ、Artifact のデータベースに保存して Claude が読み戻す。ボードは 1 プロジェクト 1 つを使い回す。Artifact のツール（claude.ai に接続した Claude Code）が必要 |

## エージェント

| エージェント | 使いどころ |
|---|---|
| `acceptance-verifier` | マージか差し戻しかを決める前に、PR や納品物を紐づく issue の受け入れ基準に照らして確かめる。issue と全レビュー（レビュー本文・inline・会話コメント、ページ送りで全件）を読み、指摘を実際のコードと突き合わせて分類し、テストをキャッシュ無しで自分で回し、定型のレポート（レビュー評価・基準ごとの ✅/❌ と根拠のコマンド・マージの推奨・スコープ外の気づき）を最終応答で返す。読み取り専用で、編集・コミット・push・GitHub への書き込みはしない。紐づく issue（複数あればそれぞれ）に受け入れ基準があれば、`pr-review-triage` がマージ判断の前に呼ぶ。呼び名は `workflow:acceptance-verifier` |

## フック

| フック | いつ | 何をするか |
|---|---|---|
| handoff | セッション開始 | 前のセッションが残した「次の入口」を注入する。書くのは `CLAUDE_PLUGIN_DATA='${CLAUDE_PLUGIN_DATA}' python3 "${CLAUDE_PLUGIN_ROOT}/hooks/handoff.py" write --entry <owner>/<repo>#<n> --state "..." --next "..."`、消すのは `... consume --entry <入口>`。注入される文面に実行できるコマンドがそのまま出る |
| issue-writeback | セッション開始・プロンプト送信・停止・終了、issue 操作の後 | 読んだ issue に決定事項を書き戻していなければ促す |
| runbook | ブラウザ・画面操作の後、停止、セッション開始 | ブラウザ・画面操作の手順を記録する。最初の操作で、GIF 録画の開始（Chrome）か要所のメモ（録画できないツール）を促す。手順書を書き忘れたら止める |
| issue-goals | issue の作成（コネクタの `issue_write` create か `gh issue create`）の後 | 新しい issue に親が無ければ、リポジトリの子 issue を持つ open な最上位の issue（子の完了数/総数）と、直近 30 日に作られた親の無い issue を、それぞれ最大 10 件 Claude に見せ（タイトルが Claude の文脈に入るため、owner・メンバー・コラボレーターが作った issue だけ）、ゴールに付けるか、3 つ以上続くならゴールを提案するか、単独のままにするかを決めさせる。止めない。`gh` が失敗したときは何も出さない |
| orchestrator-report | PR の作成・更新、issue への書き込み（コネクタか `gh`）の後 | 書き込み先のリポジトリ（フォルダの `origin` で判定。worktree を含む）で動いているセッションのうち、タイトルが `🎯` で始まるものがちょうど 1 つあり、それが自分でなければ、SendMessage で 1 行報告するよう Claude に伝える。PR / issue ごとにセッションで 1 回だけ。クラウドと Claude Projects のセッションでは動かない |
| knowledge-freshness | セッション開始（会話の要約のあとは除く） | 見直し期限を過ぎたナレッジと、期限の無いナレッジを挙げる |
| now-context | プロンプト送信 | 今の日付と時刻を 1 行足す（`[now] 2026-11-24 (Tue) 14:05 JST`）。Claude が `date` を叩かなくても時刻が分かる。時間帯は `timezone`（空ならシステムの時間帯。クラウドのセッションでは UTC。[クラウドのセッション](#クラウドのセッション)を参照）、曜日はいつも英語。止めることはない |
| artifact-ledger | Artifact の後と、`claude-artifacts` MCP サーバーでの公開・一覧の後 | 公開した Artifact をプロジェクトの `.artifacts/` に記録する（[Artifact 台帳](#artifact-台帳)） |
| dev-flow-gate | PR を作る前 | 本文に `Closes #N` / `Refs #N`（issue の無い依頼は `Refs: none (verbal request)`）と `Arch-Review:` の欄が無ければ止める |
| | PR を作った後 | 次の段（レビューと CI を待つ）を伝える |
| | ターンを終える前 | このセッションで作った PR の待ち（PR イベントの購読か Monitor）を始めていなければ、PR ごとに1回だけ止める |
| | マージの前 | このセッションで作った PR の `Closes` 先の issue に、`## Result`（以前の `## 結果` も可）を書いた・読んで確かめた記録が無ければ止める |
| commit-gate | 検証スキルが動いたとき（`/code-review` の入力、または Skill ツール経由）、そのターンの終わり、`git commit` の前と後 | 既定はオフ。オンにすると、コミットする作業ツリーに対してレビューか検証が走ったこと、コミットメッセージの `Verification:` トレーラーがそれを書いていることを確かめる。`observe` はどうしたかを伝えるだけ、`enforce` は止める |
| pr-checks（dev-flow-gate の一部） | PR 作成の前、本文の検査を通ったあと | 既定はオフ。オンにすると、リポの検査コマンド（`prChecks`）が、いま PR に出そうとしているツリーでローカルに通った記録（`checks.py run` が残す）があるかを調べる。`observe` は記録して、止めたはずの内容を伝えるだけ。`enforce` は止める |

dev-flow-gate は GitHub コネクタ（`create_pull_request`・`merge_pull_request`・`enable_pr_auto_merge`・`issue_read`・`issue_write`）と `gh` の両方を見る。同じ操作を `gh api` で行う形も見る: PR の作成（`POST repos/<owner>/<repo>/pulls`）、マージ（`PUT …/pulls/<n>/merge`）、issue の読み取りと更新（`GET`・`PATCH …/issues/<n>`）。クラウドのセッションでは GitHub が GraphQL を拒否し、`gh pr` と `gh issue` が使えないので、この形になる。本文は、先のコマンドで書いたファイルを `-F body=@<ファイル>` か `--input <ファイル>` で渡し、作成のときは `.html_url` を出力する。変数やパイプで渡した本文は確かめられないので止める。GitHub を自分では読みに行かず、判定に使うのはセッション中のツール呼び出しだけ（別のセッションで作った PR のマージは止めず、確かめるよう一言返す）。状態は `${CLAUDE_PLUGIN_DATA}/dev-flow-gate/<session_id>.json` に置き、30 日より古いものはセッションの開始時に消す。

commit-gate:

- **証跡**: 検証スキルとは、名前が `commit_gate_verifiers`（既定 `^(code-review|(.+:)?verify-.+|coderabbit:code-review)$`）に合うスキル。入力した `/code-review`（`UserPromptExpansion` イベント）と、Claude が Skill ツールで呼んだものの両方を拾う。動いたターンの終わりまでは新しい証跡として扱うので、同じターンの修正も含まれる。ターンの終わりに作業ツリーの指紋と結びつけ、それ以降は、どのセッションからも指紋が変わらない間だけ有効。ツリーが変わると、動かしたセッションにとっては古い（stale）証跡になり、他のセッションにとっては証跡なしと同じになる。
- **指紋**: `merge-base(HEAD, origin/HEAD)` から見た作業ツリーの変更（未追跡ファイルを含む）。`git diff --raw` をハッシュしたもので、一時インデックスと一時オブジェクトディレクトリで計算するのでリポには何も書かない。変更の一部だけのコミット・push・衝突のない rebase では変わらず、どのツールによる編集でも変わる。merge-base が無いときはツリーのハッシュ。
- **スタンプ**: コミットメッセージの末尾に `Verification: <種類> — <名前>`（例 `Verification: review — code-review`。種類は `review` と `verify`）か `Verification: none — <理由>` を書く。名前を書いた検証スキルは、ゲートが自分の記録と突き合わせる。検証なしのコミットは `git log origin/main --grep='^Verification: none'` で引ける。
- **`git commit` の判定**（`enforce`）: 新しい証跡があり、トレーラーが合っていれば通す。`none — <理由>` は通して explained として記録する。それ以外は止める。証跡なし、古い証跡、記録の無い検証スキルを名乗るトレーラー、トレーラー無し（足す行を示す）、読めないメッセージ（変数・エディタ）、検証した作業ツリーとステージ済みの版が違うファイルがあるときがこれに当たる（コミットがそのファイルを作業ツリーから取るとき、つまり `-a` や、`-i` の有無を問わずパスを名指ししたときは除く。`--pathspec-from-file` で渡したパスは読まないので、すべてのファイルを確かめる。引用符付きや展開で生じたリダイレクトのような語（`'>'`）や、省略した長いオプション（`--mess`）と並んだパスも、語の区別がつかないので同じく全ファイルを確かめる。引用符の無いリダイレクト（`2>&1 | tail -3`・`>/dev/null`）は引数ではないので無視する。`git rm --cached` で外したが作業ツリーに残っているファイルは違うものとして数える。ただし git が無視するファイルは、検証したツリーにも入らないので数えない。作業ツリーが汚れているだけのサブモジュールは数えない）。1 セッションで 2 回止めたら、次のコミットは通して released として記録し、回数を戻す。`observe` は止めずにどうしたかを Claude に伝え、同じ回数も数える。古い証跡は通し、トレーラーに `(stale)` を付けるよう伝える。
- **記録**: すべての判定を、セッション・リポ・ブランチ・指紋と一緒に `${CLAUDE_PLUGIN_DATA}/commit-gate/log.jsonl` に書く。コミットしたら（HEAD が動いたことで判断するので `git commit -q` も含む）、その sha とスタンプが記録に裏付けられているかを `committed` の行として書く。フック内の予期しないエラーは `error` として記録する（そのコミットは確かめていない）。初めて使うときにゲートがオンなら、そのために状態ディレクトリを作る（`off` では作らない）。`git commit` を含むのに読めないコマンド（引用符の閉じ忘れなど）は確かめず、`unparsed` として記録して Claude に伝える。`python3 "${CLAUDE_PLUGIN_ROOT}/hooks/commit_gate.py" report` で止めるはずだったものを一覧にする（`--all` で全件）。証跡と止めた回数は `${CLAUDE_PLUGIN_DATA}/commit-gate/`（その変数が無ければ `~/.claude/state/workflow/commit-gate/`）に置き、30 日より古いものはセッションの開始時に消す。
- **コスト**: `off` では何も書かず、何も言わず、ネットワークにも出ない。動くのはローカルの git だけ。Bash の各呼び出しの前は、コマンドに `git` と `commit` の両方が無ければすぐ終わり、あればリポとその設定ファイルを探すためにローカルの git を 2〜4 回読む。`duration_ms` を含む Bash 呼び出しの後には `git log -g -1` を 1 回だけ走らせる（約 10 ms、ファイルは書かない）。入力したコマンドや Skill の呼び出しでも同じようにリポのファイルを読む。セッション開始時の動きは「制限」のとおり。オンでは、コミットごとと、検証スキルが動いたターンの終わりに指紋を計算する（12,000 ファイルのリポで約 0.3 秒）。

pr-checks（PR を出す前のローカル検査）:

- **調べること**: PR を作るとき（`gh pr create` またはコネクタの `create_pull_request`）、このツリーでリポの検査コマンドが通った記録があるか。コマンドは既定ブランチの `.claude/verification.json` の `prChecks`。ツリーは commit-gate と同じ指紋（`merge-base(HEAD, origin/HEAD)` に対する作業ツリーの変更。未追跡ファイルを含む）で見分けるので、実行後に 1 か所でも編集すると記録は当てはまらなくなる。古い `prChecks` コマンドで通った記録も数えない。 通った記録はそのまま信用する。ゲートは記録を調べるだけで、検査を自分では実行しない。
- **記録の残し方**: `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/checks.py" run` が、既定ブランチのコマンドをリポの最上位で実行し、終了コードが 0 で、実行の前後で指紋が同じときに記録する（ツリーを書き換えるコマンドや、ignore されていない出力ファイルを残すコマンドは記録されず、終了コード 3）。`run --working-tree` は作業ツリーのコマンドを実行する。新しい設定を試すためのもので、記録はしない。記録はリポの中の `<git common dir>/workflow-pr-checks.json`（新しい順に 50 件）に置くので、worktree や並行セッションで共有される。同じツリーなら結果は同じだからである。 `${CLAUDE_PLUGIN_ROOT}` はプラグインのインストール先で、通常のシェルでは設定されていない。そこではパスを書き下す（ゲートのメッセージには、パスを埋めたコマンドがそのまま出る）。
- **モード**: `off`（既定）・`observe`・`enforce`。リポのファイルの `prChecksGate`、無ければ userConfig の `pr_checks_gate`。
  - `off`: PR 作成のとき、dev-flow-gate 自身の本文検査を通ったあとで、ローカルの git を 2〜4 回呼んでリポの設定を読み、そこで終わる。何も書かず、何も伝えず、何も止めない。ネットワークには出ない。ほかのツール呼び出しでは何も動かない。
  - `observe`: 止めない。PR 作成 1 回につき 1 行を記録し、通った記録が無いときは Claude に伝える。
  - `enforce`: 通った記録が無い PR 作成を止める。PR 本文に `Local-Checks: none — <理由>` があれば通す（`explained` と記録）。同じセッションで 2 回止めたら、次の作成は通す（`released` と記録）。
- **確かでないときは止めない**: 止めるのは、PR の宛先リポが PR を作るディレクトリの origin で、head がそこでチェックアウトしているブランチだと確かなときだけ。コマンドからディレクトリが分からない（`cd "$VAR" && gh pr create`）、`-R`・`GH_REPO`・コネクタの `owner` と `repo` が別のリポを指す、`--head` が別のブランチを指す、detached HEAD、既定ブランチが分からない、ゲートがオンなのに `prChecks` コマンドが無い、指紋を計算できない、同じ呼び出しの中でブランチ・ツリー・gh の既定リポを動かしうる git / gh コマンドが先にある（`git switch`・`gh pr checkout`・`gh repo set-default`）、`gh repo set-default` が `origin` 以外のリポを指している、のどれも、`observe` と `enforce` では伝えて記録するだけで、止めない（`unresolved`・`nogate`・`nocommand`・`unchecked`）。`off` では、ほかと同じく何も言わない。
- **記録**: `<git common dir>/workflow-pr-checks.log.jsonl`。通った記録のファイルの隣で、リポごと（理由も同じで、`report` は Bash から起動され、そこでは `CLAUDE_PLUGIN_DATA` がこのプラグインのものではない）。PR 作成 1 回につき 1 行で、セッション・リポ・ブランチ・head のコミット（`pr_head`）・指紋・`had_pass`・未コミットの変更があったか（`dirty`）・判定を書く。リポの中で `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/checks.py" report` を実行すると、通った記録が無かった作成を一覧できる（`--all` で全件）。記録を書けないときも判定は変わらず（`enforce` で通った記録が無ければ止める）、その行が失われたことを Claude に伝える。判定の途中でフックが失敗したときは、PR を止めず、Claude に伝え、`error` の行を記録する。`${CLAUDE_PLUGIN_DATA}/checks/blocks/`（この変数が無いときは `~/.claude/state/workflow/checks/blocks/`）に置くのは、セッションごとの拒否回数だけ。
- **PR 本文のファイル**: `gh pr create` の呼び出し自身が本文として指す未追跡ファイル（`--body-file` / `-F`）は指紋から外す。検査のあとでリポの中に本文を書いても、通った記録は消えない。検査のときにすでにあった本文ファイルのために、`run` は未追跡ファイルごとに（10 個まで）そのファイルだけを外した指紋も記録する。だから、あとで本文を直しても（dev-flow-gate に差し戻されたときなど）記録は消えない。ファイルはディスク上の同じファイルかどうかで照合するので、大文字小文字を区別しないファイルシステムでの別の綴りや、そのファイルへのシンボリックリンクでも通る。ほかに外すものは無い。ignore されていない未追跡ファイルの追加・変更・削除は変更として数える（ignore するか、検査をやり直す）。本文をリポの外に置けば、この問題は起きない。
- **コスト**: `off` では、PR 作成 1 回につきローカルの git の読み取りが 2〜4 回（ある計測で約 40 ms）。ほかのコマンドでは何も動かない。どのモードでもネットワークには出ない。

orchestrator-report は報告を促した PR / issue を `${CLAUDE_PLUGIN_DATA}/orchestrator-report/<session_id>.json` に記録する（30 日より古いファイルは書き込みのときに消す）。

## mod

| mod | 動き |
|---|---|
| `rate-limits` | 使用枠（5時間・週）を `/tmp/claude-<uid>/rate-limits.json` に書き出す。`<uid>` は `id -u`。週の残り枠を外のスクリプトが見張る用 |

出力は `{"five_hour": {"used_percentage": 17, "resets_at": 1791553800, "seen_at": 1791552278}, "seven_day": {...}}`（`resets_at`・`seen_at` は epoch 秒）。`seven_day` には週の余剰の見込みも入る。その `seen_at` 時点で計算し、書くたびに計算し直す。`burn_rate`（今週ここまでの使用率 ÷ 経過時間。% / 時。経過が 1 時間未満なら週平均の 100/168）、`projected_surplus`（リセット時に残る見込みのポイント数。`(100 - used) - 残り時間 × burn_rate × 1.2`。1.2 は 2 割の予備）、`stage`（30 以上で `high`、15 以上で `low`、それ以外は `none`）。リセット時刻を過ぎた枠には付けない。計測した 3 つの項目は名前も値も変えない。余剰をどう使うかは、ファイルを読むスクリプトが決める。枠ごとに `resets_at` が大きい方、同じなら `used_percentage` が大きい方を残す（ベストエフォート。プロセス間のロックは無いので、並列セッションがほぼ同時に書くと一時的に古い値へ戻ることがあり、次に使用率が動いたときに直る）。値が変わらなければ書かない。出力先は本人専用（700）のディレクトリで、無ければ作る。リンク・他人所有・700 以外なら何も書かない。中で一時ファイルに書いて `mv -f` で置き換える（失敗したら書かない）。mod が動くのは Claude Code の CLI（`$.process` を使うため）。0.3.0 で devtools（今の repo-setup）から移した。

## 設定（userConfig）

| キー | 既定 | 使いどころ |
|---|---|---|
| `review_heavy` | 空 | 重い PR に使うレビューツール（カンマ区切り。例: `coderabbit,codex`。`none` はツールなし）。リポの行も設定も無ければ `pr-review-triage` がユーザーに聞く |
| `review_light` | `claude` | 軽い PR に使うもの。`claude` なら Claude がレビューする。ツールの id を書けば軽い PR も重い PR と同じ扱い（ラベルを付けない） |
| `review_auto` | `off` | ツールの自動レビューが ON か（`on` / `off`）。下の「自動レビューを ON のまま使う」 |
| `rereview_threshold` | 3 | 重い指摘（Critical・P1 相当）をこの件数以上直したときだけ再レビューを頼む |
| `freshness_targets` | `~/.claude/rules:*.md,~/.claude/reference:*.md,~/.claude/skills:*/SKILL.md` | knowledge-freshness フックが調べる場所。`<dir>:<glob>` をカンマで並べる（`~` は展開。glob の `**` は再帰。ディレクトリ名にカンマは使えない）。`review_after` を過ぎたファイルと `last_reviewed` が無いファイルをセッション開始時に挙げる。空なら既定。クラウドのセッションでは既定から `skills` を外す（自分の `~/.claude/skills` はそこに無く、あるのはクラウドの環境に最初から入っているスキルだけ） |
| `commit_gate` | `off` | コミットゲートのモード。`off`・`observe`・`enforce`（それ以外の値は `off`）。リポの `.claude/verification.json` が優先する |
| `commit_gate_verifiers` | 空 | 検証として数えるスキル名の正規表現。空なら `^(code-review\|(.+:)?verify-.+\|coderabbit:code-review)$` |
| `pr_checks_gate` | `off` | PR 作成時のローカル検査のモード。`off`・`observe`・`enforce`（それ以外の値は `off`）。リポの `.claude/verification.json`（`prChecksGate`）が優先する |
| `timezone` | 空 | now-context の行に使う IANA の時間帯（`Asia/Tokyo`、`UTC` など）。空ならシステムの時間帯。解決できない名前もシステムの時間帯に戻し、フックが stderr にそう出す |

使えるツールの id は `skills/pr-review-triage/references/tools/` のファイル名（`codex`・`coderabbit`・`copilot`・`gemini`・`cursor-bugbot`）。

リポごとに変えるなら、リポの CLAUDE.md（または AGENTS.md）に行で書く。行が userConfig より優先する。行は作業ツリーではなく既定ブランチ（`origin/<既定>`）から読むので、PR で足したり変えたりした行はその PR をマージし、ローカルの `origin/<既定>` を fetch してから効く（`origin` リモートが無いリポは作業ツリーを読む）。`review-notes:` は重点的に見てほしいことを自然言語で書く行で、依頼文と Claude のレビューに渡す（振り分けの判定には使わない）:

```
review-heavy: coderabbit, codex
review-light: claude
review-auto: on
review-notes: 権限まわりの変更は特に見てほしい
```

`structural-change:` の行は、どの変更にアーキテクチャレビューが要るかの `dev-flow` の既定の基準（プラグインのリポ用とアプリケーションのリポ用の2つ）を置き換える。`review-*:` の行と違って作業ツリーからは読まず、`origin` リモートの無いリポはローカルの既定ブランチを読むので、ブランチは自分を判定するゲートを緩められない:

```
structural-change: データベースのスキーマか公開 REST API を変える変更
```

コミットゲートをリポごとに決めるには、既定ブランチに `.claude/verification.json` を置く。userConfig より優先し、`review-*:` の行と同じく `origin/<既定ブランチ>` から（ローカルの `origin/HEAD` を通して）読むので、ブランチは自分を判定するゲートを切ったり緩めたりできない。変更はマージして fetch してから効く。`origin` リモートの無いリポは作業ツリーを読む:

```json
{"commitGate": "observe", "verifiers": "^(code-review|verify-.+)$"}
```

PR を出す前のローカル検査も同じファイルに書き、同じように既定ブランチから読む。`prChecks` は `checks.py run` が実行するコマンド（`sh -c` 経由、リポの最上位で実行）、`prChecksGate` はモード。ブランチは自分に対してどちらも変えられない。マージ前に新しいコマンドを試すときは `checks.py run --working-tree` を使う（記録はしない）:

```json
{"prChecksGate": "observe", "prChecks": "npm test && npm run lint"}
```

### 自動レビューを ON のまま使う（`review-auto: on`）

ツールの自動レビューを ON のままにして、軽い PR だけラベルで外す。手動の `@coderabbitai review` も CodeRabbit の上限に 1 回ずつ数えられるので、自動レビューを止めても枠は節約できない。CodeRabbit は自動レビューの制御（ラベルなど）で外した PR を上限に数えない（[rate limits](https://docs.coderabbit.ai/management/rate-limits)）。

- 軽い PR（`review-light: claude` のとき）は、PR を作る前に判定して `review:light` ラベルを付けて作る。Claude がレビューする
- 重い PR はツールが自動で走るので、依頼のコメントは投稿せず結果を待つ
- push で軽い → 重いに変わったら、ラベルを外してツールに手動で頼む
- `review-light: coderabbit, codex` のようにツールを書くと、軽い PR にもラベルを付けず、重い PR と同じ扱いになる（ラベルの運用をやめるときの戻し方）
- `review-light: claude, codex` のように `claude` とツールを並べると、軽い PR にラベルを付けて Claude がレビューし、ラベルで外れないツール（Codex など）の自動レビューの結果も待つ。ラベルで外れるツール（CodeRabbit）を並べると自動では結果が来ないので並べない

ツール側には、ラベルの付いた PR を自動レビューから外す設定を入れる。CodeRabbit ならリポの `.coderabbit.yaml` に:

```yaml
reviews:
  auto_review:
    labels: ["!review:light"]
```

`!` で始まるラベルは否定の一致（[configuration](https://docs.coderabbit.ai/reference/configuration)）。

**未確認**（実測していない）:
1. PR を作るときに付けたラベルで、CodeRabbit が最初の自動レビューの前に外すか
2. この設定を組織単位で入れられるか（入れられなければリポごとの `.coderabbit.yaml`）
3. Codex をラベルで自動レビューから外せるか（外せなければ軽い PR でも Codex は走る）

### オーケストレータの設定（`.claude/weekly-orchestrator.json`）

`weekly-orchestrator-base` のスクリプトは、リポのサイクルの設定を `.claude/weekly-orchestrator.json` から読む。サイクル issue のタイトル（と旧形式）、タイトルの日付の曜日と週の切り方、タイムゾーン、`Cutoff` か `Submitted` か、ゴールの目印、追加で読むリポ、計画の節に足す見出し、末尾の注記、自動起票した issue に付ける Issue Fields。ファイルが無ければ、月曜〜日曜（UTC）の週で、タイトル `Orchestrator: <repo> <YYYY>-W<ww>` になる。キーと例は [`skills/weekly-orchestrator-base/references/config.md`](skills/weekly-orchestrator-base/references/config.md)。`weekly-orchestrator-setup` がこのファイルを書き、週次 issue の workflow をプラグインのリリースに固定する（`ref: workflow--v<version>`）。プラグインを更新したらこの ref も合わせる（食い違うと survey が警告する）。

### クラウドのセッション

Claude Code のクラウドのセッションでは、自分で入れた上の設定は効かず、どれも既定値になる。Claude Code は設定をユーザー設定（[`pluginConfigs`](https://code.claude.com/docs/en/settings-reference#pluginconfigs)）に保存するが、クラウドのセッションは[それを読まない](https://code.claude.com/docs/en/settings#settings-in-cloud-sessions)。個人がプラグインの設定を claude.ai で入れる場所は、公式ドキュメントに載っていない（2027-01-01 に確認）。`pluginConfigs` は管理設定でもあるので、Team・Enterprise の組織の Owner なら、[サーバー管理設定](https://code.claude.com/docs/en/server-managed-settings)で全員分を入れられる可能性がある（試していない）。

now-context の時間帯は、クラウド環境の[環境変数](https://code.claude.com/docs/en/cloud-environments#set-environment-variables)に `TZ=Asia/Tokyo`（自分の時間帯）を足して決める。`timezone` が空ならフックはシステムの時間帯を使い、それを `TZ` が決める。足したあとに始めたセッションから効く。

### ファイルの置き場

| 何か | 置き場 | アンインストールで消えるか |
|---|---|---|
| フックの状態（handoff の入口、issue-writeback、dev-flow-gate、orchestrator-report、commit-gate、pr-checks の拒否回数） | `${CLAUDE_PLUGIN_DATA}/<機能>/`（`~/.claude/plugins/data/<プラグイン ID>/`） | 消える（最後の scope から外したとき。`--keep-data` を付ければ残る） |
| 変数なしで動いたスクリプトが書いた同じ状態 | `~/.claude/state/workflow/<機能>/` | 消えない |
| `HANDOFF_STATE_DIR` を設定したときの handoff の入口 | そのディレクトリ | 消えない |
| pr-checks の通過記録とログ | `<git common dir>/workflow-pr-checks.json` と `.log.jsonl` | 消えない（クローンに属する） |
| detect-bots の `origin` に届かなかった印と、origin が最後に答えた既定ブランチとそのときのコミット | `<git common dir>/detect-bots-origin-miss` と `detect-bots-origin-head` | 消えない（クローンに属する） |
| runbook と生ログ | `RUNBOOK_ROOT`、既定は `~/.claude/runbooks/` | 消えない（自分の文書） |
| Artifact 台帳 | プロジェクトのルートの `.artifacts/`（保存先の節） | 消えない |
| review-and-fix のレビュー結果・修正計画・デバッグログ | リポの `.context/workflow/review/`・`plan/`・`logs/`。コマンドが `.context/` を `.git/info/exclude` に足す | 消えない |
| `weekly-orchestrator-setup` が置くオーケストレータのファイル: `.claude/weekly-orchestrator.json`・`.claude/skills/<名前>/SKILL.md`・`.github/workflows/weekly-cycle-issue.yml`・`AGENTS.md` / `CLAUDE.md` の節 | リポ（コミットするもの。`survey.py` と `cycle.py` は何も書かない） | 消えない |
| 利用上限（rate-limits mod） | `/tmp/claude-<uid>/rate-limits.json` | 消えない（一時ファイル） |

```bash
claude plugin uninstall workflow@shibamasa-plugins --keep-data
```

古い版から上げると、最初の実行で `~/.claude/state/issue-writeback/` と `~/.claude/state/handoff/` を新しい置き場に一度だけコピーし、古いディレクトリはバックアップとして残す。要らなくなったら消してよい。dev-flow-gate・orchestrator-report・checks・commit-gate は前から `${CLAUDE_PLUGIN_DATA}` を使っていて、変わったのは変数が無いときの置き場（`~/.claude/state/<機能>/` → `~/.claude/state/workflow/<機能>/`）だけ。こちらはコピーしない。Bash から叩いたコマンドが `~/.claude/state/workflow/` のフォールバックを使うときは、stderr にそう出る。Bash には `CLAUDE_PLUGIN_DATA` が渡らないので、フックが示すコマンドとスキルに書いたコマンド（handoff、issue-writeback、session-wrap の survey）は `CLAUDE_PLUGIN_DATA=...` で始まる。自分で叩くときもこの前置きを残す。

## コマンド

- `/workflow:dev-process:review-and-fix` — AI レビュー → 評価 → 修正計画 → 実装までを一続きで行う

## 組織の値

組織の値（GitHub 組織・既定リポ・Issue Fields・プロジェクトボード）はスキルに持たない。セッション文脈に「Organization settings」か「組織設定」という見出しの注入テキストがあればそれを、無ければプロジェクトの CLAUDE.md を読む。社内向けの値は別のプラグインから SessionStart フックで注入する想定。

## 保存先

| 環境変数 | 既定 | 中身 |
|---|---|---|
| `HANDOFF_STATE_DIR` | 未設定（`${CLAUDE_PLUGIN_DATA}/handoff`） | handoff の入口 |
| `RUNBOOK_ROOT` | `~/.claude/runbooks` | runbook の生ログと手順書 |

### Artifact 台帳

artifact-ledger フックは、プロジェクトのルートの `.artifacts/` に 2 つのファイルを置く。

- `ledger.jsonl` が正本で、git で追跡する。公開（組み込みの `Artifact` ツールか、`claude-artifacts` MCP サーバーの `publish_files`・`publish_version`・`edit_version`・`create_from_type`）のたびに 1 行（Artifact の id・URL・タイトル・説明・アイコン・バージョン・リポからの相対パスのソース・セッション id）を追記する。追記だけで、書き換えない。アイコンは公開時の `icon`（`icon` が無く、非推奨の `favicon` だけが渡されたときはそれ）で、キー `favicon` に保存し、`index.html` の先頭列に出す。MCP での公開は説明を記録しない。ソースのパスは、呼び出しがファイルを渡すときに、`index.html` として配信するファイル（無ければ先頭のファイル）を記録する。
- `index.html` は台帳から生成する（タイトル・初回公開・最終更新の表）。追跡しない前提で、フックは `.gitignore` を書き換えないので `.artifacts/index.html` を自分で足す。追記のたびに作り直し、無くなっていれば台帳から作り直す。
- worktree では親リポのルートに台帳を置くので、worktree を消しても台帳は消えない。
- `list` や `list_artifacts` を呼んでも Artifact は増えない。台帳にすでにある id についてだけ、応答の更新日を追記する（一覧には全プロジェクトの分が混ざるため）。

フックは何も出力せず、常に終了コード 0 で終わる。

## 制限

- orchestrator-report はオーケストレータを `claude agents --json` で探す。これはプロセスが動いているセッションしか返さないため、オーケストレータのプロセスが動いていない間（アプリの再起動後、そのセッションを開き直すまで等）は報告を促さない
- クラウドのセッションと Claude Projects のセッションは、手元のオーケストレータに報告しない（手元のセッションへメッセージを送れないため）
- 既定ブランチから設定を読むチェック（pr-review-triage の `review-*:` 行）が防ぐのは、ブランチの中身（コミットしたファイル・push したブランチ）で変えられるものまで。手元の git の設定と環境変数は信頼し、既定ブランチは `origin` のものを正とする。fork で作業する場合は `upstream` ではなく fork の既定ブランチになる。
- origin の既定ブランチが分からないとき（使える手元の `origin/HEAD` が無く、origin にも届かない）、チェックは動かず、その旨を出し、origin に聞き直すのは 1 時間以上あとになる。手元の `origin/HEAD` は、origin が認めたあと、それが指すブランチが動いていない間はネットワークに出ずに使う。fetch でそのブランチが動くと（たとえば既定ブランチの改名後に、古い名前でブランチが push されたとき）、次の呼び出しで origin に一度聞く。そのとき origin に届かないか、同じチェックのネットワーク処理が過去 1 時間以内に失敗していれば手元の答えを使い続けるので、origin が答えるまでは、古い既定ブランチの名前で push されたブランチが設定を与えうる。改名後に origin で消されたが prune されていない `origin/<古い既定>` は、動かない限り origin に聞き直さず、動くか `git fetch --prune` で消えるまで改名時点の設定を与え続ける。部分クローン（partial clone）で設定ファイルの中身が手元に無いときは 5 秒以内で取りにいき、失敗したら読めない扱いにして、取り直すのは 1 時間以上あとになる。
- `origin/<既定>` やその上のファイルを読めないときは、リポの `review-*:` 行を飛ばして stderr にその旨を出し、userConfig、次に既定値を使う（`review-heavy` には既定値が無いので `detect-bots.sh` は終了コード 4 で終わる）。取得済みの `origin/<既定>` は、origin より古くてもそのまま読む。
- commit-gate は忘れ防止の後押しであって、意図して避ける人への壁ではない。既定の検証スキルの正規表現はどの `verify-*` スキルも受け入れ、コミットするブランチで足したスキルも含む。`Verification: none — <理由>` も常に通る。それ以上を求めるリポは、既定ブランチの `.claude/verification.json` に `verifiers` を書く。ローカルでの証跡の偽造（イベントをフックに流し込む、状態ファイルを書き換える）は守る範囲の外。
- commit-gate はリポのファイルをローカルの `origin/HEAD` からしか読まないので、呼び出しごとの処理はネットワークに出ない。`origin/HEAD` が無いときは、セッション開始時に origin に一度だけ聞いて保存する（リポごとに 1 時間に 1 回まで）。ただし userConfig でゲートをオンにしているか、リポの HEAD か作業ツリーに `.claude/verification.json` があるときに限る。git は `GIT_TERMINAL_PROMPT=0` で、ssh はユーザー自身のコマンド（`GIT_SSH_COMMAND`・`core.sshCommand`・`GIT_SSH`）に BatchMode を付けて動かすので、パスワード待ちで止まることはない。それまではゲートしない（`git remote set-head origin --auto` でも直る）。既定ブランチでだけオンにしていて、手元にまだマージしていないリポは、マージするかユーザーがオンにするまで見えない。
- リポのファイルの `commitGate` が `off` / `observe` / `enforce` 以外（`"bogus"` のような打ち間違いや `true`）なら無視して userConfig に従う。ゲートがオンならコミットごとに `config_invalid` として記録して伝える。userConfig が未設定なら、ゲートはオフのまま何も言わない。
- commit-gate は `cd "$VAR" && git commit`・`git -C "$VAR" commit`・`cd - && git commit`・ディレクトリを付けない `pushd`・スタックを越える `popd`・`GIT_DIR=… git commit`・`git --git-dir=… commit` のコミット先を判別できない。これらはセッションのディレクトリで判定せず、どのモードでも止めない（コミット先がゲートの無いリポかもしれないため）。ゲートがオンなら `unresolved` として記録し、Claude にリポを名前で書くよう求める（`git -C <パス> commit`）。`cd ~-`・`cd ~+` も判別できないものとして扱う。引用符付きの `"~"`（文字どおり `~` という名前のディレクトリ）はホームディレクトリとして読む。env に無いオプションを付けた `env` もコミット先を判別できないものとして扱う。`$PWD`・`${PWD}`・`$(pwd)`・`` `pwd` ``・`$(git rev-parse --show-toplevel)` は追いかける。`( … )` の中の `cd` はサブシェルの終わりで戻り、`pushd` / `popd` はスタックを持ち、`env -C <dir>` は `<dir>` でコミットしたものとして扱う。
- `git add -p` で一部のハンクだけをステージしたファイルは、ステージ版と作業ツリー版が食い違うので止める。検証したのは作業ツリーで、ステージした部分ではないため。このようなコミットには `Verification: none — <理由>` を書く。
- `sh -c`・`bash -lc` などは `sh -c -- '…'` も含めて 3 段まで読む。それ以外のシェル（`fish -c`・`pwsh -c`）は読まない。
- 符号化できないコマンド（メッセージに対になっていないサロゲート）があるとフックは素通しになる。そのコミットは確かめず、`error` の行を記録する。
- `-a` の後の `--no-all` や、省略した長いオプションの値が `-a` に見えるもの（`--mess -a`）は、そのとおりには読まない。全追跡ファイルをステージするコミットとして扱うので、ステージ内容の確認は飛ぶ。
- リダイレクトは内部で `__SHELL_REDIR__` という語で印を付けている。コマンドにこの語をそのまま書くと、次の語がフックの読む内容から消えることがある。
- commit-gate は `env -S '…'`・`eval`・`xargs`・`$(which git)`・引用符で分けた名前（`"g""it"`）・git のエイリアス・`python -c`・`make` などを通したコミットを読まない。Bash の各コマンドの後に HEAD の最新の reflog を 1 回だけローカルで見て、確認で見えなかったコミットがそのコマンドの間にできていれば、`unseen: true` 付きの `committed` として記録する。observe モードでこれがどれくらい起きるかが分かる。「そのコマンドの間」を判断するためにフックの入力の `duration_ms` を使い、無ければ記録しない。同じコミットはセッションごとに 1 回だけ記録する。
- commit-gate の証跡は、検証スキルが呼ばれたことを表し、終わったことや通ったことは表さない。長い自律ターンでは、早くに呼んだ検証スキルがそのターンの終わりまで新しい証跡のまま残る。
- commit-gate はコネクタ経由のコミット（`push_files`・`create_or_update_file`）と、`git merge`・`rebase`・`cherry-pick`・`revert` によるコミットを見ない。
- pr-checks が見るのは作業ツリーで、push されたものではない。指紋には未コミット・未 push の変更が入るが、PR に出るのは push 済みの head である。記録の `dirty` は未コミットの変更があった作成を示す。push していないコミットは検出しない。
- pr-checks が記録するのは、コマンドの終了コードが 0 だったことだけ。テストを飛ばす `prChecks` コマンドでも記録は残り、`Local-Checks: none — <理由>` は常に受け入れる。ローカルでの記録の偽造（git ディレクトリの `workflow-pr-checks.json` の編集、環境変数）は、commit-gate と同じく防ぐ対象の外。
- pr-checks は、パーサが `gh pr create` や `gh api` での PR 作成と読めないコマンドで作った PR（`eval`・`xargs`・エイリアス・スクリプト・`hub`・Web ページ）を見ない。開いている PR にコミットを push したときに調べ直すこともしない。
- pr-checks がツリーを読むのは Bash コマンドが動く前である。同じ呼び出しの中で、ブランチ・ツリー・gh の既定リポを動かしうる git / gh コマンドが先にあると（`git switch b && gh pr create`・`git commit … && gh pr create`・`gh pr checkout 5 && gh pr create`・`gh repo set-default … && gh pr create`）`unresolved` になる（`git push`・`fetch`・`add`・`status`・`gh pr view` など読むだけのものはならない）。同じ呼び出しの中でファイルを書き換えるそれ以外のコマンド（`sed -i … && gh pr create`・`rm x && gh pr create`）は検出しない。`gh repo set-default` が `origin` 以外のリポを指しているとき、`-R` の無い作成は `unresolved` になる。
- pr-checks は、削除された PR 本文のファイルを、ほかの削除された未追跡ファイルと見分けられない。検査のときにあった本文ファイルをあとで削除すると（`--body` に切り替えたとき）、変更として数える。検査のときに未追跡ファイルが 10 個を超えていた場合は、その中の本文ファイルを直しても変更として数える。検査のときにあった本文ファイルが、リポの中のシンボリックリンクとその実体の両方である場合も同じ。検査をやり直すか、本文をリポの外に置くこと。
- pr-checks は、実行のたびにツリーを変えるコマンド（`.gitignore` に入っていないビルド出力やレポート）では記録を残せない。出力を ignore しないと、ゲートは `would_block` のままになる。`enforce` では、同じセッションの 3 回目の作成が `released` として通る。
- pr-checks がリポのファイルを読むには、ローカルの `origin/HEAD` が要る。無い `origin/HEAD` を埋めるセッション開始時の問い合わせは commit-gate のもので、commit-gate の条件でしか動かない。`pr_checks_gate` だけがオンで `origin/HEAD` が無いとき、PR は止めず、`git remote set-head origin --auto` を実行するよう Claude に伝える。
- pr-checks の記録は、きれいに通った rebase や既定ブランチのマージをまたいで残る。指紋は merge-base に対するブランチの変更なので、同じ変更が新しい土台に乗っても数える。検査が動いたのは古い土台の上である。そこは PR の CI が受け持つ。
- `checks.py run` は、リポの既定ブランチが宣言したコマンドを、呼び出した人のシェルの権限で実行する。信用していないクローンでは、リポのファイル自身が `enforce` をオンにでき、そのとき拒否メッセージはそのコマンドの実行を Claude に求める。許可の確認に出るのは `checks.py run` で、その裏のコマンドではない。拒否メッセージにはコマンドが出る（400 字を超えるときは長さだけ）。信用していないクローンでは先にそのコマンドをユーザーに見せるよう、Claude に伝える。テストスクリプトと同じく、実行させる前に既定ブランチの `.claude/verification.json` の `prChecks` を読むこと。
- プロジェクトの `.claude/settings.json` はプラグインを無効にでき（`enabledPlugins`）、セッションの環境変数も設定できる（`env`）。このファイルを変える PR は人が差分を見る必要がある。止められるのは managed settings だけ。

## 前提

macOS / Linux、`python3`（3.9 以上。macOS 標準の `/usr/bin/python3` は 3.9）、`git`、`gh`、`jq`

## テスト

```bash
bash plugins/workflow/tests/run-all.sh
claude plugin test plugins/workflow   # rate-limits mod
```
