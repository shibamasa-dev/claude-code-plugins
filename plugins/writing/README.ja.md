# writing

[English](README.md) | 日本語

社外の読み手に出す文書を書くためのスキル。

## インストール

```text
/plugin marketplace add shibamasa-dev/claude-code-plugins
/plugin install writing@shibamasa-plugins
```

## スキル

| スキル | 使いどころ |
|---|---|
| `doc-flow` | チームの外の人が読む文書を書く。まずは客先向けの調査レポート。作業の順番と関門を受け持ち、文や体裁の検査は入っている検査スキルに任せる |

`doc-flow` は 8 つの手順で進む。

1. **骨子**: 話の筋の型（`consult`・`compare`・`problem-target`・`inform`）、文書の種類の reference、案件の `writing-playbook.md` から作る。読み手、読んだあとにすること、結論とそれを書く章、章ごとの主張、図の一覧
2. **関門**: 骨子をユーザーが承認する。承認までは資料を集めず、本文も書かない。聞ける人がいなければ、骨子の置き場を伝えて止まる
3. **資料**: 章の主張ごとに集める。反証は読み手の規模に当てはまるものだけ残し、数で決めない
4. **図**: 骨子の図の一覧から作る（`diagram` プラグインがあれば使う）
5. **本文**: 承認された骨子どおりに書く
6. **構造の検査**: `doccheck.py` のあと、入っている検査スキルを回す
7. **論旨だけを読む**: 新しい subagent が見出し・各章の最初の段落・図だけを読み、どんな結論に読めるかを返す
8. **差し戻し**: 教訓を `writing-playbook.md` に 1 行ずつ足してから、次の骨子に戻る

### 構造の検査が fail にするもの

| fail | いつ |
|---|---|
| `approval` | 骨子に承認が無い、または承認のあとで変わった |
| `outline` | 骨子に欠けている項目がある |
| `figures-zero` | 図も出典の切り抜きも 1 つも無い |
| `figure-list` | 骨子の図の一覧にある図が本文に無い |
| `chapters` | 本文の H2 の章が骨子と違う |
| `conclusion-chapter` | 結論が、骨子の指定と違う章で初めて出てくる |

本文の字数・表の数・見出しの数は出すだけで、合否には使わない。読み手が文書を受け入れるかどうかはこれらでは決まらず、図の最低数を決めるとそれ自体がノルマになるため。図は、骨子の図の一覧に書いた文字列（画像のパス、差し込みの行のファイル名、キャプション）で見つけるほか、Markdown の画像・`<img>`・`<svg>`・`<figure>`・`mermaid` のブロックも数える。

### 呼び出す検査スキル

| 層 | 入っていれば使うスキル |
|---|---|
| 文（日本語） | [coji/natural-japanese](https://github.com/coji/natural-japanese) の `natural-japanese` |
| 論旨を 1 行ずつ | 同じプラグインの `critical-thinking` |
| 図 | このマーケットプレイスの `diagram:typed-diagram`・`diagram:one-page-diagram` |
| 文より上の層・出典 | 手元にある文書レビューや資料集めのスキル |

スキルが入っていない層は「検査していない」と報告する。

## 設定

設定項目もフックも無い。プラグインのデータディレクトリには何も置かない。

### ファイルの置き場

| もの | 置き場 |
|---|---|
| 文書 | ユーザーが置く場所 |
| `writing-playbook.md`（教訓・読み手ごとの前提・実物の書き直し前後） | 文書を置くフォルダ。文書のフォルダからリポのルートまで上にたどって、いちばん近いものを使う。文書と一緒にコミットする |
| `outline.md`・`argument-read.md` | 文書のリポの `.context/writing/<文書名>/`（`.context/` は `.git/info/exclude` に足す）。git のリポの外では、文書の隣に `<文書名>.outline.md`・`<文書名>.argument-read.md` |

## 制限

- 文書の種類は、いまは調査レポートだけ。提案書と週報は、あとで reference のファイルを足す
- `doccheck.py` が読むのは Markdown。HTML に組み立てる文書は、元の Markdown を検査する
- 反証が読み手の規模に当てはまるか、章が結論へ向かっているかは判断の仕事で、スクリプトは見ない

## 必要なもの

- Python 3.9 以上（標準ライブラリだけ）

## テスト

```bash
bash plugins/writing/tests/run-all.sh
```
