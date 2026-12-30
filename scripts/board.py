#!/usr/bin/env python3
"""「すぐやる」の道具。答えが1つに決まる仕事を受け持つ（標準ライブラリだけで動く）。

  board.py intake  intake.json                          まだ聞いていないことを挙げる
  board.py days    2027-02-26 [-3]                      曜日と祝日、3営業日前（後）を出す
  board.py check   board.json                           点検する
  board.py start   board.json 出力フォルダ --intake intake.json   ページと書き込む一覧を作る（見本は --sample）
  board.py pull    作業フォルダ --from 読んだファイルのあるフォルダ board=… todos=… …
                                                        読んだデータをまとめ、反映していない内容を並べる
  board.py apply   作業フォルダ                         patch.json を点検し、書き込む一覧を作る
  board.py page    作業フォルダ                         画面を入れ替えるページと、版の記録を作る（pull のあと）
  board.py preview board.json（state.jsonも可） 控え.html   手元で見られるHTMLを作る
  board.py sample  board.json                           日付を今日に合わせた見本のデータを書き出す
  board.py --version                                    入っている版を出す

どれも --today 2027-01-12 で今日の日付を変えられる。終了コードは 0＝できた、1＝直すことがある、2＝使い方の間違い。
"""
import argparse, datetime, json, pathlib, re, sys

sys.dont_write_bytecode = True
import days, rules, sync

DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def sample(today):
    """見本の日付を、文章の中のものも含めて今日に合わせてずらす"""
    data = json.loads((pathlib.Path(__file__).resolve().parent.parent / "references" / "sample-board.json").read_text(encoding="utf-8"))
    base = datetime.date.fromisoformat(data["board/main"]["updated"])
    gap = today - base

    def iso(m):
        return (datetime.date.fromisoformat(m[0]) + gap).isoformat()

    def md(m):
        d = days.near(m, base) + gap
        return (f"{d.year}/" if m[1] else "") + (days.show(d) if m[4] else f"{d.month}/{d.day}")

    def walk(x):
        if isinstance(x, dict):
            return {k: walk(v) for k, v in x.items()}
        if isinstance(x, list):
            return [walk(v) for v in x]
        if not isinstance(x, str) or x.startswith("https://"):
            return x
        return days.TEXT.sub(md, DATE.sub(iso, x))

    return walk(data)


MOCK = r"""<script>{
const D0=__DATA__,L=[];let K='suguyaru:'+location.pathname,S=D0;try{const o=JSON.parse(localStorage.getItem(K)||'null');if(o){const F=JSON.parse(o.from),N=o.now;S=JSON.parse(JSON.stringify(D0));
/* 作り直しても、本人が押したことは引き継ぐ。Claudeが同じ項目を直していたら、そちらを使う */
for(const p in N){if(/^(drafts|prefs)\//.test(p)){S[p]=N[p];continue}if(!S[p]||!F[p])continue;for(const k of ['done','doneAt','choice','note','decidedAt','assumed','status'])if(JSON.stringify(N[p][k])!==JSON.stringify(F[p][k])&&JSON.stringify(S[p][k])===JSON.stringify(F[p][k]))S[p][k]=N[p][k]}}}catch(e){}
const from=JSON.stringify(D0);const snap=p=>({id:p.split('/').pop(),exists:p in S,data:()=>S[p]});const fire=()=>{try{localStorage.setItem(K,JSON.stringify({from,now:S}))}catch(e){}L.forEach(f=>f())};
const db={doc:p=>({get:async()=>snap(p),set:async d=>{S[p]=d;fire()},update:async d=>{S[p]={...S[p],...d};fire()},onSnapshot:n=>{const f=()=>n(snap(p));L.push(f);f()}}),collection:c=>({onSnapshot:n=>{const f=()=>n({docs:Object.keys(S).filter(k=>k.startsWith(c+'/')).map(snap)});L.push(f);f()}})};
const T='__TODAY__';if(T){const D=Date,z=new D(T+'T09:00:00').getTime()-D.now(),n=()=>D.now()+z;window.Date=class extends D{constructor(...a){a.length?super(...a):super(n())}static now(){return n()}}}
window.previewStore=S;window.claude={use:async n=>n==='db'?db:null};
}</script>
"""


def preview(data, out, today):
    page = (pathlib.Path(__file__).resolve().parent.parent / "assets" / "board.html").read_text(encoding="utf-8")
    i = page.rindex("<script>")
    js = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    pathlib.Path(out).write_text(page[:i] + MOCK.replace("__DATA__", js).replace("__TODAY__", today or "") + page[i:], encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ver = pathlib.Path(__file__).resolve().parent.parent / "VERSION"
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("cmd", choices=["intake", "days", "check", "start", "pull", "apply", "page", "preview", "sample"])
    a.add_argument("args", nargs="+")
    a.add_argument("--version", action="version", version=ver.read_text(encoding="utf-8").strip() if ver.exists() else "不明（VERSIONがない）")
    a.add_argument("--today", default="")
    a.add_argument("--intake")
    a.add_argument("--sample", action="store_true")
    a.add_argument("--retry", action="store_true")
    a.add_argument("--same")
    a.add_argument("--from", dest="base", default="")
    o = a.parse_intermixed_args()
    today = days.parse(o.today) if o.today else datetime.date.today()
    if not today:
        a.error("--today は実在する日付を YYYY-MM-DD で書く")
    need = {"start": 2, "preview": 2}.get(o.cmd, 1)
    if len(o.args) < need or o.cmd not in ("pull", "days") and len(o.args) > need:
        a.error(f"{o.cmd} に渡すものの数が違う")
    first = o.args[0]
    try:
        if o.cmd == "intake":
            return sync.show_intake(sync.load(first) if pathlib.Path(first).exists() else {})
        if o.cmd == "days":
            n = o.args[1] if len(o.args) > 1 else "0"
            if not days.parse(first) or not re.fullmatch(r"-?\d{1,3}", n) or len(o.args) > 2:
                a.error("days 2027-02-26 -3 のように書く")
            print("\n".join(days.report(first, int(n), today)))
            return 0
        if o.cmd == "start":
            return sync.start(first, o.intake, o.args[1], today, o.sample)
        if o.cmd == "pull":
            return sync.pull(first, o.args[1:], today, o.retry, o.same, o.base)
        if o.cmd == "apply":
            return sync.apply(first, today)
        if o.cmd == "page":
            return sync.page(first)
        if o.cmd == "sample":
            sync.save(first, sample(today))
            print("見本：" + first)
            return 0
        data = sync.load(first)
        if isinstance(data, dict) and "docs" in data:
            data = sync.plain(data)
        data = rules.modern(data)
        err, warn = rules.check(data, today)
        sync.tell(err, warn)
        if err:
            return 1
        if o.cmd == "preview":
            preview(data, o.args[1], o.today)
            print("プレビュー：" + o.args[1])
        elif not warn:
            print("問題なし")
        return 0
    except (sync.Stop, ValueError) as e:
        print(f"止めた：{e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
