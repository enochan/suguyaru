<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.svg">
  <img src="docs/logo.svg" alt="すぐやる /suguyaru" width="320">
</picture>

# すぐやる（/suguyaru）

催促や依頼のメールを渡すと、Claudeがやることを洗い出し、1枚のボードにして、終わるまで一緒に進めるスキルです。ボードのボタンを押すとClaudeに届き、作業の結果がボードに戻ります。

[紹介ページ](https://enochan.github.io/suguyaru/)で、ボードの見本を押して試せます。

*A Claude skill that turns an email thread into a live, two-way task board for one case. [English summary](#in-english)*

![やることが、今日・数日以内・数週間以内に分かれて並ぶボード](docs/board.png)

画面の案件は、すべて架空のものです。

## こんなときに

- 返事が止まっていて、何から手を付ければよいか分からない
- 相手と期限がある案件を、数日から数か月かけて進める
- 決めることが残っていて、何を比べて決めればよいか整理したい

1つの案件に、ボードを1枚作ります。複数案件をまとめた週の予定づくりや、1回で終わる作業には向きません。

## できること

- **やること**：P0（今日）、P1（7日以内）、P2（それより先）に分かれます。日が進むと自動で上がります。
- **判断**：あなたが決めることは、紫の印で出ます。選ぶときの軸と、おすすめが付きます。
- **いまの状況**：何が決まり、次に何が要るかを、いつも画面の上に1文で出します。
- **段取り**：動かせない日（締切や開催日）から逆算します。営業日は祝日も入れて数えます。
- **下書きと入力**：GmailやSlack、GoogleのシートなどをClaudeにつないでおくと、下書きや入力をClaudeが行い、できた場所のリンクをボードに出します。
- **自動で保存**：押したこと、決めたこと、書きかけの文字が残ります。
- **引き継ぎ**：「他のAIに引き継ぐ」を押すと、経緯とこれからやることを、1つのmdファイルに保存できます。

メールやメッセージの送信、公開、人を招く予定の作成は、必ず本人が行います。ほかの人も見るシートや文書には、あなたがボタンを押してから入力します。

| 判断 | 概要と段取り |
|---|---|
| ![選ぶときの軸と、おすすめが付いた選択肢](docs/decision.png) | ![概要と、節目の日が入った段取り](docs/plan.png) |

## 必要なもの

- スキルを使えるClaude（デスクトップアプリ、またはClaude Code）
- ブラウザ（claude.aiにログインした状態で、ボードを開きます）
- Python 3.9以上（追加のライブラリは要りません）
- データの保存とコメントに対応したArtifact。使えない環境では、見るだけのHTMLファイルを作ります。
- Gmail、Slack、Googleドライブなどの接続（なくても使えます）。Claudeの設定の「コネクタ」でつなぎます。

## 入れ方

入れる前に、[SKILL.md](SKILL.md)と[scripts](scripts/)の中身を見て、問題がないか確かめてください。

1. このページの「Code」から「Download ZIP」を選び、zipを開きます。
2. フォルダの名前を`suguyaru`に変えます。
3. 次の場所に置きます。`SKILL.md`が`suguyaru`のすぐ下にあれば完了です。

| パソコン | 置く場所 |
|---|---|
| Windows | `C:\Users\（ユーザー名）\.claude\skills\suguyaru` |
| Mac | `/Users/（ユーザー名）/.claude/skills/suguyaru` |

Claudeで新しい会話を開き、`/suguyaru`が候補に出れば使えます。出ないときは、Claudeを開き直してください。

やめるときは、`suguyaru`のフォルダを消します。作ったボードは残ります。

## はじめかた

次のどれか1つを送ってください。

**1. メールや資料がある（おすすめ）**

```
/suguyaru この件を、終わるまで一緒に進めて。

（ここにメールの文章を貼る。URLやファイルでもよい）
```

**2. まだ頭の中にしかない**（質問に答えるだけで始められます）

```
/suguyaru
```

**3. 先にどんなものか見たい**

```
/suguyaru 見本を見せて。
```

最初の1件には、返事が止まっているものや、期限が近いものが向いています。

### 送ったあとの流れ

1. Claudeが材料を読みます。個人情報が含まれていれば、続けてよいかを先に聞きます。
2. 材料から分からなかったことを、まとめて1回だけ質問します（多くて5つ）。短い答えでかまいません。急ぐときは「このまま作って」と送ってください。
3. ボードができ、いちばん急ぐことを1つ伝えます。
4. ボードのリンクを**ブラウザで**開き、ブックマークします。**Claudeのアプリは開いたまま**にします。押した内容が、アプリの会話に届くためです。
5. ボタンをはじめて押すと、許可を求められることがあります。許可すると、Claudeに届きます。

### 2回目から

同じ会話でも新しい会話でも、これだけで続きから進みます。

```
ボードを見て。
```

### 先に伝えておくと、質問が減ります

| 伝えること | 例 |
|---|---|
| 終わりの形 | 「3/20のまつりで配り終えたら完了」 |
| 期限 | 「3/12までに納品したい」 |
| 探してよい場所 | 「メールとドライブを探して」 |
| 関連チャンネル | 「SlackのこのチャンネルのURLも載せて」 |
| 自分の役割 | 「僕は取りまとめ役で、作業は別の人」 |

## 困ったとき

| 困ったこと | すること |
|---|---|
| ボードの上に赤い文が出る | ブラウザで開き直します。アプリの中のウィンドウでは、押した内容が届かないことがあります |
| 押したのに、Claudeが動かない | チャットに「ボードを見て」と送ります。押した内容は残っています |
| 下書きが作られない | Claudeの設定の「コネクタ」でサービスをつなぎ、チャットで「つないだ」と送ります。それまでは文面をコピーして使えます |
| 営業日が合わない | 会社の休みと年末年始は入っていません。チャットで伝えると直します |

## 情報の扱い

- ボードの内容は、あなたのArtifactのデータとして保存されます。作った直後は、あなただけが見られます。
- 氏名や連絡先は書かず、「先方」「講師」のように役割で書く作りです。ただし、見落としをすべて防げるわけではありません。共有する前に中身を確かめてください。
- `scripts/`のコードは、手元のファイルを読み書きするだけで、外部とは通信しません。
- 個人情報や機密情報の扱いは、所属組織の決まりに従ってください。

## 作りについて

答えが1つに決まる仕事はコードが、読み取りと文章はClaudeが受け持ちます。

| コード | Claude |
|---|---|
| 質問の抜け、営業日と祝日、点検、優先度、更新日や完了の印、書き込む一覧 | 材料の読み取り、質問の言い回し、やることの切り分け、文面、判断の軸とおすすめ、いまの状況の1文 |

```
SKILL.md      Claudeが読む手順書
assets/       ボードの画面（HTML1枚）
scripts/      点検、日付の計算、作成、更新
references/   データの形、Artifactの扱い方、架空の見本
tests/        データと画面の試験
evals/        Claudeに解かせて出来を見る課題
VERSION       いまの版の番号
CHANGELOG.md  版ごとの変更
docs/         紹介ページ（index.html）と、このREADMEの画像
```

直したときは、次の2つを通してください。画面の試験にはChromeかEdgeが要り、1分ほどかかります。

```
python -m unittest tests/test_data.py
python -m unittest tests/test_screen.py
```

### 版の出し方

ふだんの変更は`dev`に集め、出すときに`main`へ入れます。`main`は、いつでも使える版だけにします。

1. `dev`から枝を作って直し、`dev`へのプルリクエストを出します。使う人に関わる変更は、[CHANGELOG.md](CHANGELOG.md)の先頭に`## 未リリース`の見出しを作って書き足します。
2. 出すときは、`dev`で`VERSION`の番号を上げ、`## 未リリース`をその番号に変えます。番号の決め方はCHANGELOG.mdにあります。
3. `dev`から`main`へのプルリクエストを出して入れます。このときsquashは使いません。`dev`と`main`の履歴がずれるためです。
4. 試験に通ると、タグ（`v0.1.0`の形）とリリースが自動でできます。`VERSION`が前と同じなら、何も出ません。

入っている版は`python scripts/board.py --version`で分かります。

不具合の報告や見本に、実際の案件の内容、氏名、連絡先を入れないでください。

## ライセンス

[MIT License](LICENSE)です。仕事でも個人でも、自由に使い、直し、配れます。配るときは、`LICENSE`の著作権表示と許諾文を残してください。無保証です。

## In English

**Suguyaru** ("get it done now") is a Claude skill for seeing a single case through to the end. Give Claude an email thread or a brief. It asks up to five questions, then builds a live board with your tasks (today, within 7 days, later), decisions with criteria and a recommendation, a schedule and a log. Buttons on the board reach Claude, and its results come back to the board.

Claude drafts and checks. You do the sending and publishing.

- **Requires**: Claude desktop app or Claude Code, a browser signed in to claude.ai, and Python 3.9+ (standard library only)
- **Install**: put this folder at `~/.claude/skills/suguyaru`
- **Start**: `/suguyaru`, followed by your email or brief
- **Language**: the board and instructions are in Japanese, and business days follow Japanese public holidays
- **License**: [MIT](LICENSE)
