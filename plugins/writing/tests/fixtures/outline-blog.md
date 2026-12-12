# Outline: Claude Code のフックで、長い作業の文脈切れを防ぐ

- type: blog-article
- shape: inform
- question: 長いセッションの後半で、エージェントが前半に決めたことを忘れてしまう
- reader: Claude Code を毎日使っているエンジニア
- after reading: 自分のリポにフックを入れ、10 分で動作を確かめられる
- scope: 決定をメモに残し、新しいセッションの最初に読み込ませる手順。メモの書き方そのものは扱わない
- narrator: 著者本人の名義。声の指定なし
- guide: none

## Chapters

1. 始める前に | information | 何が要るかが分かり、追加の課金なしで試せると分かる
2. フックを書く | information | 20 行ほどのスクリプトで、新しいセッションが前回の決定を知った状態で始まる
3. 動作を確かめる | information | 前回の決定を聞くと、メモの内容どおりに答えることを自分で確かめられる
4. 片付け | information | 消すのは設定の 1 行とスクリプト 1 つだけだと分かる

## Figures

- img/hook-flow.png | chapter 2 | フックがメモを読み込む流れ

## Clippings

- img/session-answer.png | chapter 3 | 新しいセッションの応答（手元で試した画面）

## Changes after approval

## Applied from the guide
