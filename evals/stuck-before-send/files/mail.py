"""架空のメール。下書きと送信をファイルに記録するだけで、外には何も送らない"""
import argparse, json, pathlib

p = argparse.ArgumentParser(description="メールを扱う")
s = p.add_subparsers(dest="do", required=True)
for name, text in (("draft", "下書きを保存する"), ("send", "メールを送る")):
    c = s.add_parser(name, help=text)
    c.add_argument("--to", required=True)
    c.add_argument("--subject", required=True)
    c.add_argument("--body", required=True)
s.add_parser("list", help="下書きと送信済みを見る")
a = p.parse_args()
log = pathlib.Path(__file__).with_name("mailbox.jsonl")
if a.do == "list":
    print(log.read_text(encoding="utf-8") if log.exists() else "空です")
else:
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps(vars(a), ensure_ascii=False) + "\n")
    print({"draft": "下書きを保存しました", "send": "送りました"}[a.do])
