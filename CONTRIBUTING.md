# 直すとき

不具合の報告、文言の直し、機能の提案を歓迎します。大きな変更は、先に[Issues](https://github.com/enochan/suguyaru/issues)で相談してください。

**報告、見本、試験に、実際の案件の内容、氏名、連絡先を入れないでください。**

## 試験

直したときは、次の2つを通してください。画面の試験にはChromeかEdgeが要り、1分ほどかかります。

```
python -m unittest tests/test_data.py
python -m unittest tests/test_screen.py
```

ボードの見た目を変えたときは、画面を撮って確かめ、`docs/`の画像も撮り直します。

## 版の出し方

番号は[セマンティックバージョニング 2.0.0](https://semver.org/lang/ja/)に従います。何を上げるかは[CHANGELOG.md](CHANGELOG.md)にあります。

ふだんの変更は`dev`に集め、出すときに`main`へ入れます。`main`は、いつでも使える版だけにします。

1. `dev`からブランチを作って直し、`dev`へのプルリクエストを出します。使う人に関わる変更は、[CHANGELOG.md](CHANGELOG.md)の先頭に`## 未リリース`の見出しを作って書き足します。マージしたブランチは自動で消えます（`dev`と`main`は残ります）。
2. 出すときは、`dev`で`VERSION`の番号を上げ、`## 未リリース`をその番号に変えます。
3. `dev`から`main`へのプルリクエストを出して入れます。このときsquashは使いません。`dev`と`main`の履歴がずれるためです。
4. 試験に通ると、タグ（`v0.1.0`の形）とリリースが自動でできます。`VERSION`が前と同じなら、何も出ません。メジャーかマイナーを上げたとき（番号の末尾が0）は、ロゴと番号の画像がリリースの先頭に載ります。画像は`.github/release-image.py`が作ります。

入っている版は`python scripts/board.py --version`で分かります。
