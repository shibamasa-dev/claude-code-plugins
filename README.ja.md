# claude-code-plugins

[English](README.md) | 日本語

[![ci](https://github.com/shibamasa-dev/claude-code-plugins/actions/workflows/ci.yml/badge.svg)](https://github.com/shibamasa-dev/claude-code-plugins/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Claude Code 用のプラグインマーケットプレイス。日々の開発で使っているガード・運用スキルを、汎用にして公開したもの。

> [!IMPORTANT]
> プラグインは手元のマシンでフックやスクリプトを動かす。入れる前に、そのプラグインの README（と `hooks/`）を読む。

## 導入

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install guards@shibamasa-plugins
/plugin install workflow@shibamasa-plugins
/plugin install testing@shibamasa-plugins
/plugin install repo-setup@shibamasa-plugins
/plugin install creative@shibamasa-plugins
/plugin install diagram@shibamasa-plugins
/plugin install lint@shibamasa-plugins
/plugin install inventory@shibamasa-plugins
/plugin install instructions@shibamasa-plugins
/plugin install research@shibamasa-plugins
/plugin install hr@shibamasa-plugins
/plugin install agent-bridge@shibamasa-plugins
/plugin install codex-bridge@shibamasa-plugins
/plugin install print@shibamasa-plugins
/plugin install personal-knowledge@shibamasa-plugins
/plugin install writing@shibamasa-plugins
/plugin install consulting@shibamasa-plugins
```

どれも独立していて、必要なものだけ入れられる。

## プラグイン

| プラグイン | 中身 |
|---|---|
| [guards](plugins/guards/README.ja.md) | 作業を止めるフック。破壊的な削除・未マージ worktree の削除・古い既定ブランチからの push。リポ構成のルール（ルールファイルを置いたときだけ）。マージの後のローカルのマージ先ブランチの追従。`--json` なしの `gh issue view --comments`（gh-comments-guard）と `pip freeze`（pip-freeze-guard）も止める。`publish_patterns` を設定すると、`gh` コマンドと GitHub コネクタ経由で公開リポへ出す issue / PR の文面が、自分で登録した非公開値のパターンに当たらないかも調べる（publish-guard。見えない範囲は guards の README に書いてある） |
| [workflow](plugins/workflow/README.ja.md) | 依頼からマージまでの開発フロー（PR のレビューの振り分けと待ち方を含む）・issue 運用・セッションの引き継ぎ・runbook 記録などのスキルとフック、使用枠をファイルへ書き出す mod |
| [testing](plugins/testing/README.ja.md) | テストを設計して回す。Gherkin のテストケース作成・設計書のルールを壊してテストが気づくかの確認・成果物の検証・全体テストのゲート |
| [repo-setup](plugins/repo-setup/README.ja.md) | リポの立ち上げ。基本設定の点検・アプリのリポの設計フェーズを 0→1 で進める（`design-flow`）・クラウド環境のセットアップ・プロジェクト専用の実アプリ検証スキルの作成（`verification-skill-builder`）・Python の venv の置き場と掃除（`python-venv`）・TypeScript のリポジトリを 3D の地図にして非公開の Artifact に出し、マージのあとに更新する（`module-map`。モジュールは設計のマップから取る） |
| [creative](plugins/creative/README.ja.md) | 画像生成プロンプト（画像の履歴を SQLite か Postgres に残す）と、コードで描くモーション動画のスキル |
| [diagram](plugins/diagram/README.ja.md) | 図をコードで描くスキル。`one-page-diagram` は全体像や概念の一枚図を SVG で描き、要素の種別が混ざらないようにする。`typed-diagram` はフロー図・シーケンス図・状態遷移図・ER 図・C4 を Mermaid で、提案書や客先向けの資料には SVG で描く。どちらも1枚の図の上で論点を順に示せる。どちらも、描いた図を表示して確かめてから渡す。確かめられなかったときはそう伝える |
| [lint](plugins/lint/README.ja.md) | スキルを作るための道具群。skill-planner（作る前の計画）と skill-lint（スキルに作った人・会社・マシンの固有情報が混ざっていないかを調べ、配布してよいかを報告する）。DESIGN.md を編集したら lint するフックも |
| [inventory](plugins/inventory/README.ja.md) | 手持ちの物の在庫DB。Claude が写真から登録し、読めなかった項目は `needs_review` に残し、NFKC 正規化した検索で引ける。既定は SQLite、Postgres / Supabase にも直結かコネクタ経由で置ける |
| [instructions](plugins/instructions/README.ja.md) | 同梱した指示ファイルを `~/.claude/CLAUDE.md` と同じ扱いで読み込ませる mod。同じ作業ルールがどのマシンでも効く。返答の言語とファイルのリンク、生きた Artifact の提案の指示が入っている。managed settings や Team / Enterprise のプランで Claude Code の組み込みガードが入る環境では効かない |
| [research](plugins/research/README.ja.md) | X や Web を読むスキル群。`research-x` は選んだ X アカウントについて xAI の X 検索に問い合わせ、はっきりしたアップデート告知だけを、指定した言語と口調で要約し、1 件ずつ Slack に流す。状態はチャンネルの履歴だけで持つ。`read-x-article` は URL から X のポストや X Article を fxtwitter API 経由で 1 件読んで要約し、頼まれたときだけ Markdown で保存する |
| [hr](plugins/hr/README.ja.md) | 日本向けの人事・労務の事務。今は `employee-certificate` だけ。会社が社員に出す証明書（保育園・学童の申込みに付ける就労証明書、在籍証明書、退職証明書、収入証明）を、先方の Excel 様式に項目名で対応づけて記入する（レイアウトが変わっても埋まる）。会社と社員のデータはプラグインの外に置いた利用者のファイルから読む |
| [agent-bridge](plugins/agent-bridge/README.ja.md) | 自分の Supabase に置くメッセージキューを通して、Claude Code とほかの AI エージェントが双方向にやり取りする。どのエージェントも自分のトークンで同じ API を使い、webhook かポーリングで起こされる。待ち受け中の Claude Code セッションはメッセージが届くと起きる。セットアップ用のスキルが、Supabase プロジェクトにブリッジを作り、Vault の秘密をダミー値で登録する（本物はあとで入れる） |
| [codex-bridge](plugins/codex-bridge/README.ja.md) | ログイン済みの Codex CLI を 2 通りに使う MCP サーバー。`codex_ask` は Codex のスレッドで GPT に聞き、Claude が続きを頼める。`codex_call_tool` は OpenAI 自身のコネクタのツール（動画のフレームを返し、Claude が目で見られる Video Understanding など）を GPT のターンなしで実行する |
| [print](plugins/print/README.ja.md) | 手元のファイル（PDF・画像・テキスト・HTML・Markdown）を CUPS の `lp` で印刷する。既定は白黒・両面長辺とじ・A4・普通紙で、ページ番号つき。プリンタが受け付けるオプションを `lpoptions -l` から選び、受け付けない設定は報告し、送る前にページ数・紙の枚数・設定を示す |
| [personal-knowledge](plugins/personal-knowledge/README.ja.md) | 個人のデータを手元のマシンに貯めるスキル群。`get-chrome-history` は前回以降に増えた Chrome の閲覧履歴を読み、サービスごとにまとめて興味の傾向を示す。覚えたドメインはプラグインのデータディレクトリにある自分用の `knowledge.json` に入る。`relationship-ledger` は知り合いや会った人の台帳（名刺、どこで会ったか、SNS アカウント、出典付きのメモ、状態のラベル）を非公開で持つ。既定は SQLite で、Postgres・Supabase にも置ける。`kb-context` は手元の Markdown のメモのフォルダをキーワードで、Gemini の API キーがあれば意味でも検索し、見直しの時期が来たメモを挙げる |
| [writing](plugins/writing/README.ja.md) | 社外の読み手に出す文書を書く。ほかの人が判断や作業に使う文書をレビューする。短い公開投稿の下書きを作る。`doc-flow` は調査レポート・提案書・手引き（導入手順書・操作の手引き）・ブログ記事・スライドの手順と関門を受け持つ。問い・読み手・暫定の結論の骨子を承認してから書き、材料で結論が変われば関門に戻る。図と出典の切り抜きは章の主張ごとに先に決め、構造をスクリプトで検査し、文の検査の前に新しい読み手に論旨を読ませ、差し戻しから得た教訓は適用範囲つきで guide の 1 行にする。`doc-review` は仕上がった文書を（社内向けも社外向けも）、同じ reference に照らして文より上の層でレビューする。検査は、入っている検査スキルを呼び、同じことを自分では持たない。`social-post` は手元の材料から投稿・スレッド・引用・返信の下書きを作って承認を求める。投稿はせず、長さは X と同じ数え方で数える |
| [consulting](plugins/consulting/README.ja.md) | コンサルティング案件のためのスキル。`enterprise-map` は、客先の組織図・業務フロー・システム一覧・ヒアリングのメモを、id でつながる7つの表にまとめる。会社が何をしているかから、どのシステムを残し、替え、まとめ、やめるかまでを扱う。どの行にも、出典と、確認済み・推測・未確認の別を書く |

スキル・フックの一覧と設定は、各プラグインの README にある。

### 旧名からの移行（2026-10）

review は workflow に入り、devtools は repo-setup に、docs は creative に名前が変わった。前の名前で入れていたら入れ直す:

```text
/plugin uninstall review@shibamasa-plugins
/plugin uninstall devtools@shibamasa-plugins
/plugin uninstall docs@shibamasa-plugins
/plugin marketplace update shibamasa-plugins
/plugin install workflow@shibamasa-plugins
/plugin install repo-setup@shibamasa-plugins
/plugin install creative@shibamasa-plugins
```

review の設定（`review_heavy`・`review_light`・`review_auto`・`rereview_threshold`）は workflow の同じキーに入れ直す。

## 言語

英語を基本にし、各プラグインを日本語から英訳している途中。プラグインの CHANGELOG に「メッセージとスキル本文を英語にした」版が載るまでは、そのプラグインのメッセージとスキル本文は日本語のまま。どちらでも Claude は話しかけた言語で返し、スキルの description には日本語の発動フレーズも入れてある。日本語の README は各 `README.md` の隣の `README.ja.md`。

## 前提

- macOS / Linux、`python3`、`git`、`gh`
- `repo-setup` の `module-map` は Node.js と npm、JUnit 形式の報告を書けるテスト
- `motion-video` は Node.js・Chrome・ffmpeg
- `inventory` と `creative` は `uv`（MCP サーバーの起動に使う）
- `research` の `research-x` は xAI の API キーと Slack の bot token
- `agent-bridge` は Supabase のプロジェクトと、セットアップ用の Supabase コネクタ（claude.ai のコネクタか MCP サーバー）
- `codex-bridge` は ChatGPT でログインした Codex CLI
- `print` は CUPS（`lp`）、poppler、HTML・Markdown・テキストを変換するなら Chrome。qpdf と pandoc は任意
- `personal-knowledge` の `get-chrome-history` は Google Chrome か Chromium、`relationship-ledger` は `uv`（MCP サーバーの起動に使う）

## コントリビュート

コミット前の検査フックの入れ方、version の上げ方、リリースの手順は [CONTRIBUTING.md](CONTRIBUTING.md)。脆弱性の報告は [SECURITY.md](SECURITY.md)。

## ライセンス

[MIT](LICENSE)
