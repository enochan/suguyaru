<p align="center">
  <a href="https://enochan.github.io/suguyaru/"><picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.svg">
    <img src="docs/logo.svg" alt="すぐやる /suguyaru" width="340">
  </picture></a>
</p>

<p align="center">
  <a href="https://github.com/enochan/suguyaru/releases"><img src="https://img.shields.io/github/v/release/enochan/suguyaru?color=c9302c" alt="最新のバージョン"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/enochan/suguyaru?color=175e7a" alt="MIT License"></a>
</p>

<p align="center"><a href="https://enochan.github.io/suguyaru/">紹介ページ（見本を押して試せます）</a>　|　<a href="#in-english">English</a></p>

# すぐやる（/suguyaru）

**止まっている案件を、終わるまで一緒に進めるClaudeのスキルです。**

催促や依頼のメールを渡すと、Claudeがやることを洗い出し、1枚のボードにします。ボードのボタンを押すとClaudeに届き、作業の結果がボードに戻ります。

![やることが、今日・数日以内・数週間以内に分かれて並ぶボード](docs/board.png)

<sub>画面の案件はすべて架空のものです。</sub>

## まず試す

[Node.js](https://nodejs.org/)があれば、次の1行でスキルを入れられます（ほかの方法は「[入れ方](#入れ方)」）。

```
npx skills add enochan/suguyaru -g -a claude-code
```

Claudeで新しい会話を開き、次のように送ると、架空の案件のボードができます。

```
/suguyaru 見本を見せて。
```

## こんなときに

- 返事が止まっていて、何から手を付ければよいか分からない
- 相手と期限がある案件を、数日から数か月かけて進める
- 決めることが残っていて、何を比べて決めればよいか整理したい

1つの案件に、ボードを1枚作ります。複数案件をまとめた週の予定づくりや、1回で終わる作業には向きません。

## 考え方

- **開いて数秒で、次にやることが分かります。** 忙しい人には案件の全体を頭に入れ直す時間がありません。いちばん急ぐことを上に出し、いまの状況を1文で添えます。
- **ボードは報告書ではなく作業台として使います。** 状況が変わったら、その場で直します。古い見出しが1つ残るだけで、ボード全体が信用されなくなるためです。
- **送信や公開は本人が行います。** Claudeが受け持つのは、調べる、下書きを作る、頼まれたシートや文書に入力する、確かめるところまでです。メールやメッセージの送信、公開、人を招く予定の作成はしません。
- **間違えやすい計算と点検はコードがします。** 曜日や営業日の計算と書き忘れの点検は、Claudeに任せずPythonのコードで行います。

## できること

- やること：P0（今日）、P1（7日以内）、P2（それより先）に分かれます。日が進むと、優先度が自動で上がります。
- 判断：あなたが決めることには紫の印が付きます。選ぶときの軸と、おすすめが付きます。
- いまの状況：何が決まり、次に何が要るかを、いつも画面の上に1文で出します。
- 段取り：動かせない日（締切や開催日）から逆算します。営業日は祝日も入れて数えます。
- 下書きと入力：GmailやSlack、GoogleのシートなどをClaudeにつないでおくと、下書きや入力をClaudeが行い、できた場所のリンクをボードに出します。
- 自動で保存：押したボタン、決めたこと、書きかけの文字が残ります。
- 添付：Claudeへの質問や報告に、zip、Word（docx）、PDF、画像、md、txt、csvなどを付けられます。入力欄に貼り付けるか、「ファイルを付ける」で選びます。ExcelとPowerPointは、PDFかCSVに直して付けてください。動画は付けられません。
- 引き継ぎ：「他のAIに引き継ぐ」を押すと、経緯とこれからやることを、1つのmdファイルに保存できます。

ほかの人も見るシートや文書には、あなたがボタンを押してからClaudeが入力します。

| 判断 | 概要と段取り |
|---|---|
| ![選ぶときの軸と、おすすめが付いた選択肢](docs/decision.png) | ![概要と、節目の日が入った段取り](docs/plan.png) |

## 必要なもの

- スキルを使えるClaude（デスクトップアプリ、またはClaude Code）
- ブラウザ（claude.aiにログインした状態で、ボードを開きます）
- Python 3.9以上（追加のライブラリは要りません）
- データの保存とコメントに対応したArtifact。使えない環境では見るだけのHTMLファイルを作ります。
- Gmail、Slack、Googleドライブなどの接続（なくても使えます）。Claudeの設定の「コネクタ」でつなぎます。

## 入れ方

スキルの手順はClaudeが読み、コードはあなたのパソコンで動きます。入れる前に、[SKILL.md](SKILL.md)と[scripts](scripts/)の中身を見て、問題がないか確かめてください。

### 1行で入れる

Node.jsが要ります。

```
npx skills add enochan/suguyaru -g -a claude-code
```

更新するときは同じ1行をもう一度実行します。

### Gitで入れる

```
git clone https://github.com/enochan/suguyaru.git ~/.claude/skills/suguyaru
```

更新するときは次を実行します。

```
git -C ~/.claude/skills/suguyaru pull
```

### zipで入れる

1. [リリース](https://github.com/enochan/suguyaru/releases/latest)から`suguyaru-（番号）.zip`を保存して開きます。
2. 中の`suguyaru`フォルダを、次の場所に置きます。`suguyaru`フォルダのすぐ下に`SKILL.md`があれば完了です。

| パソコン | 置く場所 |
|---|---|
| Windows | `C:\Users\（ユーザー名）\.claude\skills\suguyaru` |
| Mac | `/Users/（ユーザー名）/.claude/skills/suguyaru` |

更新するときは新しいzipの`suguyaru`フォルダに置き換えます。

### 入ったか確かめる

Claudeで新しい会話を開き、`/suguyaru`が候補に出れば使えます。出ないときはClaudeを開き直してください。使うのをやめるときは、`suguyaru`フォルダを消します。作ったボードは残ります。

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
4. ボードのリンクを**ブラウザで**開き、ブックマークします。**Claudeのアプリは開いたまま**にします。押した内容がアプリの会話に届くためです。
5. ボタンをはじめて押すと、許可を求められることがあります。許可すると、Claudeに届きます。

### 2回目から

同じ会話でも新しい会話でも、これだけで続きから進みます。

```
ボードを見て。
```

### 先に伝えておくとよいこと

次のことを最初に伝えておくと、質問が減ります。

| 伝えること | 例 |
|---|---|
| 終わりの形 | 「3/20のまつりで配り終えたら完了」 |
| 期限 | 「3/12までに納品したい」 |
| 探してよい場所 | 「メールとドライブを探して」 |
| 関連する資料、Slackチャンネル、GitHubリポ | 「このチャンネルのURLも載せて」 |
| 自分の役割 | 「僕は取りまとめ役で、作業は別の人」 |

## 困ったとき

| 困ったこと | すること |
|---|---|
| ボードの上に赤い文が出る | ブラウザで開き直します。アプリの中のウィンドウでは、押した内容が届かないことがあります |
| 押したのに、Claudeが動かない | チャットに「ボードを見て」と送ります。押した内容は残っています |
| 下書きが作られない | Claudeの設定の「コネクタ」でサービスをつなぎ、チャットで「つないだ」と送ります。それまでは文面をコピーして使えます |
| 営業日が合わない | 会社の休みと年末年始は、休みとして数えていません。チャットで伝えると直します |

## 情報の扱い

- ボードの内容はあなたのArtifactのデータとして保存されます。作った直後は、あなただけが見られます。
- 氏名や連絡先は書かず、「先方」「講師」のように役割で書く作りです。ただし、見落としをすべて防げるわけではありません。共有する前に中身を確かめてください。
- `scripts/`のコードは手元のファイルを読み書きするだけで、外部とは通信しません。
- 個人情報や機密情報の扱いは、所属組織の決まりに従ってください。

## 限界

- ボードの画面と手順は日本語だけです。営業日は日本の祝日で数えます。
- 読み取りはClaudeが行うので、やることや期限の抜け、読み違いは起こります。ボードを材料と見比べてから進めてください。
- 画面の試験はChromeで行っています。スマホの表示は、Chromeの画面の幅を狭めた試験のほか、実機でも確かめました。ただし、すべての機種では試していません。
- Claude以外のAIのツールでは動きません。ボードがClaudeのArtifactを使うためです。

## 作りについて

答えが1つに決まる仕事はコードが、読み取りと文章はClaudeが受け持ちます。

**コードがすること**

- まだ聞いていない質問を挙げる
- 営業日と祝日を数える
- 優先度（P0、P1、P2）を日付から決める
- 更新日や完了の印を付ける
- ボードのデータを点検し、ボードに書き込む内容の一覧を作る

**Claudeがすること**

- 渡された材料を読み取り、やることに切り分ける
- 質問の言い回しと、メールなどの文面を考える
- 判断の軸とおすすめを出す
- いまの状況を1文でまとめる

### フォルダの構造

```
suguyaru/
├── SKILL.md                Claudeが読む手順書
├── assets/
│   └── board.html          ボードの画面（HTML1枚）
├── scripts/
│   ├── board.py            コマンドの入口
│   ├── days.py             曜日、祝日、営業日の計算
│   ├── rules.py            ボードのデータの点検
│   └── sync.py             質問の抜け、作成、読み取り、更新
├── references/
│   ├── data.md             データの形
│   ├── publish.md          Artifactの扱い方
│   └── sample-board.json   架空の見本
├── docs/
│   ├── index.html          紹介ページ
│   └── *.png, *.svg        このREADMEの画像とロゴ
├── tests/                  データと画面の試験
├── evals/                  Claudeに解かせて出来を見る課題
├── CHANGELOG.md            バージョンごとの変更
├── CONTRIBUTING.md         直すときと、新しいバージョンを出すときの手順
├── VERSION                 いまのバージョンの番号
└── LICENSE                 MIT License
```

## 不具合の報告と提案

[Issues](https://github.com/enochan/suguyaru/issues)へどうぞ。**実際の案件の内容、氏名、連絡先は書かないでください。** 画面の画像を付けるときは、見本のボードで撮ると安全です。

コードや手順を直すときは、[CONTRIBUTING.md](CONTRIBUTING.md)を見てください。

## ライセンス

[MIT License](LICENSE)です。仕事でも個人でも、自由に使い、直し、配れます。配るときは`LICENSE`の著作権表示と許諾文を残してください。無保証です。

個人で作ったもので、Anthropicの公式のものではありません。

## In English

**Suguyaru** ("get it done now") is a Claude skill for seeing a single case through to the end. Give Claude an email thread or a brief. It asks up to five questions, then builds a live board with your tasks (today, within 7 days, later), decisions with criteria and a recommendation, a schedule and a log. Buttons on the board reach Claude, and its results come back to the board.

Claude drafts and checks. You do the sending and publishing.

- **Requires**: Claude desktop app or Claude Code, a browser signed in to claude.ai, and Python 3.9+ (standard library only)
- **Install**: `npx skills add enochan/suguyaru -g -a claude-code`, or clone this repository to `~/.claude/skills/suguyaru`
- **Start**: `/suguyaru`, followed by your email or brief. To see a sample first, send `/suguyaru 見本を見せて。`
- **Language**: the board and instructions are in Japanese, and business days follow Japanese public holidays
- **License**: [MIT](LICENSE)

This is a personal project, not an official Anthropic product.
