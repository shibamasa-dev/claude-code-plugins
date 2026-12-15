# codex-bridge

[English](README.md) | 日本語

ログイン済みの Codex CLI を、Claude が 2 通りに使えるようにする MCP サーバー。GPT に聞くか、GPT を挟まずに OpenAI 自身のコネクタのツールを実行する。

## インストール

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install codex-bridge@shibamasa-plugins
```

先に Codex CLI へ ChatGPT でログインしておく（`codex login`）。プラグインはそのログインを使う。自前の API キーは持たず、認証情報を読むこともない。

## 2 つのモード

```text
Claude ─ codex_ask ───────────────> Codex App Server ─> GPT のターン ─> 回答          （エージェントモード）
Claude ─ codex_call_tool ─────────> Codex App Server ─> コネクタのツール ─> 実行結果  （ダイレクトモード。GPT のターンなし）
```

モードごとに専用の `codex app-server` プロセスを初回に起動し、セッションが終わるまで使い続ける。

| ツール | 何をするか |
|---|---|
| `codex_ask` | `prompt` を Codex の GPT に送り、`thread_id`・`cwd`・`ephemeral`・`response` を返す。返った `thread_id` を渡すと続きになり、渡さなければ毎回新しい会話になる。Codex 側のスキル・プラグイン・設定が効く。スキルを使うときはプロンプトに名前を書く |
| `codex_list_apps` | アカウントから見える OpenAI のコネクタを、利用可否と有効・無効つきで一覧にする |
| `codex_list_tools` | 直接実行できるツールの一覧。`connectorId` で絞り込み、`schemas: true` で説明と入力スキーマを足し、`refresh: true` で Codex のアプリのキャッシュを使わずに取り直す |
| `codex_call_tool` | そのうち 1 つを実行し、テキスト・画像・音声をそのまま返す |

`codex_ask` の引数:

| 引数 | 省略したとき |
|---|---|
| `thread_id` | 新しい会話 |
| `cwd` | 新しい会話では OS の一時領域に作る新しいフォルダ。続きの会話では前回のフォルダ。指定するなら既存の絶対パスか、新しい一時フォルダを表す `temp` |
| `sandbox` | 毎回 `read-only`。`cwd` のファイルを Codex に編集させるときは、その都度 `workspace-write` を渡す |
| `ephemeral` | 新しい会話では `false`。会話は Codex の履歴に残る。`true` ならメモリの中だけ。続きの会話では始めたときの値のままで、変えられない |
| `model`・`reasoning_effort` | Codex の既定値（`model` はプラグインの設定でも決められる） |

## 動画を見る

直接実行ではローカルのファイルをアップロードできない。Codex がファイルをアップロードするのは GPT のターンの中だけだからだ。そのため、ローカルの動画では最初に短い GPT のターンが 1 回要り、そのあとはすべて直接実行になる。

1. `codex_ask`: 「Video Understanding の `get_metadata` をこの絶対パスで 1 回呼び、JSON をそのまま返して」。`source_ref` が返る
2. `codex_call_tool` で `video_understanding.video_view` にその `source_ref` を渡す。フレームが時刻つきの画像で返り、Claude が自分の目で見る

「codex-bridge でこの動画を見て」と頼めばよい。サーバーの instructions が、GPT の説明で済ませず自分で見るよう Claude に伝える。音声は WAV ファイルで返り、Claude Code がディスクに保存する。Claude は音を聞けないので、話している内容が要るときは文字起こしのツールを使う。

## OpenAI に送られるもの

- `codex_ask` のプロンプトと、回答のために Codex が読んだもの。あなたの ChatGPT アカウントと、そのデータ設定のもとで送られる
- ファイル: Codex がファイルを受け取るツールを呼ぶと、そのファイルは OpenAI のストレージへアップロードされる。`sandbox: read-only` ではこれを防げない。コネクタが外部に及ぼすほかの作用も防げない
- `codex_call_tool` の引数。毎回 OpenAI のコネクタのサービスへ送られる

`codex_ask` のターンは、ふつうの Codex のターンと同じくプランの Codex の利用枠を使う。直接実行が何かの上限に数えられるかは確かめていない。

## ダイレクトモードが届く範囲

コネクタを出すのは、ID が `connector_openai_` で始まり、提供元が OpenAI で、あなたのアカウントで利用でき、有効になっているときだけ。サードパーティのコネクタと、Codex の設定にある MCP サーバーは出さない。この確認は実行の直前にも毎回行う。App Server が提供元を返さないときは、Codex 自身が入れたプラグイン（`CODEX_HOME` の `plugins/cache/openai-curated-remote`）のうち ID が一致するものの author で判定する。それでも提供元が分からないコネクタは除外し、件数を `missingDeveloperCount` に出す。手元の Codex のインストールを信頼する方式で、署名の検証ではない。

ツールは実行時に探すので、一覧はアカウントによって違い、OpenAI 側の変更にも追従する。

> [!WARNING]
> ツールの中には、ページをゴミ箱に入れる・共有する、ペットを削除する、アプリをアンインストールする・権限を変えるといった、状態を変えるものがある。Claude Code の `codex_call_tool` への許可はそのすべてにまとめて効くので、常時許可にしない。使わないコネクタは `exclude_connectors` で隠す。Codex からの承認の求めにはブリッジは応じず、その呼び出しは失敗する。

## 設定

| キー | 既定値 | 意味 |
|---|---|---|
| `codex_path` | 空（PATH の `codex`） | `codex` コマンドのパス。Claude Code がシェルの PATH を引き継がずに起動したとき用 |
| `model` | 空（Codex の既定） | モデルを指定しない新しい `codex_ask` の会話で使うモデル |
| `exclude_connectors` | 空 | ダイレクトモードから隠すコネクタの ID をカンマ区切りで。例: `connector_openai_plugin_management`。`codex_ask` は制限しない |

`/plugin` で設定するか、`echo '{"model":"<model>"}' | claude plugin configure codex-bridge@shibamasa-plugins --values-stdin` のあと `/reload-plugins` を実行する。

### ファイルの置き場所

| 何を | どこに |
|---|---|
| `direct/discovery.sqlite3`: これまでに見たコネクタとツールの ID・名前と日時。新しいものを `discovery.firstSeen` で 1 回だけ知らせるため。引数や結果は入らない | プラグインのデータフォルダ（`~/.claude/plugins/data/<plugin id>/`） |
| 新しい会話の作業フォルダ（`codex-bridge-*`） | OS の一時領域。あとでその会話を続けることがあるので、プラグインは消さない |
| 会話 | Codex 自身の履歴（`CODEX_HOME`、通常は `~/.codex`）。`ephemeral` が true なら残らない |
| アップロードしたファイル | OpenAI のストレージ。プラグインからは消せない |

プラグインを最後の 1 か所からアンインストールすると、`--keep-data` を付けない限りデータフォルダは消える。消えても、何を「新しい」とみなすかが最初に戻るだけ。ほかの 3 つは残る。

## OpenAI 製の codex プラグインとの違い

OpenAI が出している Claude Code 用の `codex` プラグイン（1.0.6 と比較）は、コーディングの作業が中心。Codex にレビューさせるスラッシュコマンド、タスクを Codex に渡すサブエージェント、バックグラウンドのジョブ、セッションの Codex への引き継ぎ、任意のレビューゲートがある。このプラグインにはどれも無い。代わりに、Claude が自分の作業の途中で呼べる MCP ツール、`thread_id` で指定する会話、`codex` プラグインには無い OpenAI のコネクタのツールの直接実行がある。両方を同時に入れて使える。

## 制限

- **インターフェースは変わりうる。** ここで使うメソッドは [App Server のドキュメント](https://developers.openai.com/codex/app-server)に載っていて、Codex 0.177.4 のプロトコルのスキーマでも実験的の印は付いていない。ただし OpenAI は App Server を深い組み込み向けと位置づけていて、プロトコル全体の安定は約束していない。コネクタのサーバー名（`codex_apps`）、コネクタの ID、ファイル引数の目印、Codex のプラグインキャッシュの構成はドキュメントに無く、Codex の更新でダイレクトモードが動かなくなることがある
- **試した範囲。** macOS と Codex CLI 0.177.4 で、新規・継続・別々の会話での `codex_ask`、2 つの一覧、生成した 8 秒の動画での Video Understanding の 4 ツールを確かめた。ほかのコネクタ（ChatGPT Space・Pets・Plugin Management・Capture）のツールは一覧に出ることだけを確かめ、実行していない。`workspace-write` はファイルを 1 つ作らせて確かめた。Linux、長い動画、`source_ref` の有効期間は確かめていない
- セッションで最初の直接実行は、Codex がアプリの一覧を読み込むため 40 秒ほどかかることがある。直接実行は 120 秒、`codex_ask` は 30 分で打ち切る
- 同じモードの呼び出しは 1 つずつ処理する。Claude を中断しても、始まった GPT のターンは止まらない
- 直接実行の途中で接続が切れても、プラグインは再実行しない。効果が出ていないかを確かめてから呼び直す
- `codex_list_tools` を `schemas: true` で `connectorId` なしに呼ぶと、Claude Code の出力の上限を超えることがある。コネクタで絞り込む

## 前提

- macOS か Linux、`python3` 3.9 以降（標準ライブラリだけ）
- ChatGPT でログインした [Codex CLI](https://github.com/openai/codex)。どのコネクタがあるかはアカウントによる

## テスト

```bash
bash plugins/codex-bridge/tests/run-all.sh    # 偽の App Server 相手。Codex は要らない
bash plugins/codex-bridge/tests/run-live.sh   # 手元の Codex CLI を使い捨てのホームで動かす。ログインも GPT の回答も要らない。CI では動かない
```
