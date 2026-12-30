"""質問の抜けを見る（intake）、作る材料をそろえる（start）、画面を入れ替える（page）、読む（pull）、直す（apply）"""
import datetime, hashlib, html, json, os, pathlib, re

import days, rules

ROOT = pathlib.Path(__file__).resolve().parent.parent
COLL = ("board", "todos", "decisions", "waits", "unknowns", "plan", "log", "inbox", "prefs")
MARK = "prefs/page"  # どの版の画面を出してあるか。start と page が書き、pull が見比べる
CAPS = {"comments": {}, "downloads": True, "assets": {}, "db": {"rules": [{"path": "", "read": "admin", "write": "admin"}]}}
BATCH = 50  # db_write_files が1回に受け付ける数

# 作る前に、本人から集めること。上から順に聞く
SLOTS = {
    "goal": ("終わりの形", "どうなったら、この件は終わりですか"),
    "deadline": ("相手と期限", "誰に、いつまでに、何を返しますか"),
    "now": ("いまの状況", "もう済んだことと、いま止まっていることは何ですか"),
    "role": ("役割と決める人", "自分で決められることは何ですか。ほかの人の承認が要ることはありますか"),
    "sources": ("材料と触れない範囲", "見ておくべきメール・資料・チャンネルはありますか（URLか貼り付けで）。探さないほうがよい場所や、触れないほうがよいことはありますか"),
}
# 聞いても分からなかったとき、「まだ分からないこと」に載せる文。材料の範囲は本人への確認だけなので載せない
DARK = {
    "goal": "どうなったら終わりかが、まだ決まっていません。",
    "deadline": "誰に、いつまでに返すかが、まだはっきりしていません。",
    "now": "どこまで済んでいるかが、まだ確かめられていません。",
    "role": "自分で決められることと、承認が要ることの区別が、まだ分かっていません。",
    "more": "本人もまだ分かっていません。",
}
# 載せるときに付ける、次にすること
NEXT = {
    "goal": "どうなったら終わりかを決めて、書いて送る",
    "deadline": "相手と期限を確かめて、書いて送る",
    "now": "済んだことと止まっていることを、書いて送る",
    "role": "承認が要ることを上司か担当に聞く",
    "more": "分かる人に聞いて、書いて送る",
}
MAX = 5
UNKNOWN = "不明"

# 押された内容ごとに、見直す所
FIX = {
    "done": "次のやること、相手に送ったなら waits に待つ返事を足す、終わった plan の done。verify が付いていれば実物を見る",
    "reopen": "戻した理由に合わせて how と plan の done",
    "decide": "決定で変わる todos（文面も）・about・summary・plan・waits・unknowns。相手に聞く、断る、知らせることは todos に足す",
    "ask": "reply に、その場で手が動く答え",
    "found": "分かったなら unknowns を resolved に。todos・about・plan・headline のうち変わる所。まだ残るなら next。質問なら reply",
    "assume": "仮の答えで変わる todos（文面も）・plan。やめたなら元に戻す。unknowns は resolved にしない",
    "request": "頼まれた下書きや入力をして、link と reply、題（「内容を見て送る」など）",
}
# 待っている返事（waits/…）で押されたとき
WAIT = {
    "answer": "返事の中身で決まった次のやることを todos か decisions に足す（なければ、いらない理由）。関係する todos・unknowns・plan・about も直し、reply に「次は何をするか」を書く。答えが足りなければ done を false に戻し、聞き直すことを reply に書く",
    "reopen": "待ち続ける期限（due）と、返事を受けて足した todos",
    "request": "催促を todos に足して文面か下書きを付け、due を直し、どこにあるかを reply に書く",
}
WORD = {"answer": "返事が来た", "done": "できた", "reopen": "未完了に戻した", "decide": "決めた", "ask": "質問・報告", "request": "依頼", "found": "不明への返事", "assume": "仮で進める・やめる"}
OWN = ("threadId", "doneAt", "decidedAt")  # ボードかこのコードが書く項目


class Stop(Exception):
    """続けられない理由。そのまま表示する"""


def real(path):
    """Windowsの長い名前でも開けるようにする"""
    p = os.path.abspath(path)
    return "\\\\?\\" + p if os.name == "nt" and not p.startswith("\\\\") else p


def read(path):
    try:
        with open(real(path), encoding="utf-8-sig") as f:
            return f.read()
    except OSError:
        raise Stop(f"ファイルを開けない：{path}")


def load(path):
    try:
        return json.loads(read(path))
    except json.JSONDecodeError as e:
        raise Stop(f"JSONの書き方が違う：{path} の{e.lineno}行目（{e.msg}）")


def save(path, data):
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(real(path), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=1))


def plain(state):
    """state.json（版つき）を、点検や控えに使う「パス：中身」に戻す"""
    return rules.modern(raw(state))


def raw(state):
    """読んだままの「パス：中身」"""
    return {p: x["data"] for p, x in state["docs"].items() if not p.startswith(rules.SKIP)}


# ---- 質問 ----

def intake(data):
    """(聞くこと, 確かめること, 分からないままのこと)"""
    if not isinstance(data, dict) or not isinstance(data.get("more", {}), dict):
        raise Stop("intake.json は「項目：答え」の { } にする（more も { }）")
    extra = [k for k in data if k not in (*SLOTS, "more", "go")]
    if extra:
        raise Stop(f"intake.json に使えない項目がある：{'、'.join(extra)}")
    ask, sure, dark = [], [], []
    for key, name, q, a in [(k, n, q, data.get(k)) for k, (n, q) in SLOTS.items()] + [("more", q, q, a) for q, a in data.get("more", {}).items()]:
        guess = a.get("guess") if isinstance(a, dict) else None
        if a == UNKNOWN or data.get("go") and (not a or guess):
            dark.append((key, name, q, guess))
        elif guess:
            sure.append((name, guess))
        elif not a:
            ask.append((name, q))
        elif not isinstance(a, str):
            raise Stop(f"intake.json の {name} は、文字か {{\"guess\": \"…\"}} で書く")
    return ask, sure, dark


def show_intake(data):
    ask, sure, dark = intake(data)
    n = len(ask) + len(sure)
    if not n:
        print("質問は済んだ。ボードを作れる")
    else:
        print(f"本人に1回でまとめて聞く（{min(n, MAX)}問）")
        rows = [f"確かめる｜{a}：「{g}」で合っているか" for a, g in sure] + [f"聞く｜{q}" if a == q else f"聞く｜{a}：{q}" for a, q in ask]
        for i, r in enumerate(rows[:MAX], 1):
            print(f"{i}. {r}")
        if n > MAX:
            print(f"残り{n - MAX}問は聞かず、答えを「{UNKNOWN}」にする")
    for _, name, _, _ in dark:
        print(f"分からないまま進む：{name}")
    return 0


# ---- 作る ----

def start(board, given, out, today, sample):
    data = rules.modern(load(board))
    if not sample:
        if not given:
            raise Stop("--intake intake.json が要る（見本なら --sample）")
        ask, sure, dark = intake(load(given))
        if ask or sure:
            raise Stop("まだ聞いていないことがある。先に board.py intake で確かめて、本人に聞く")
        if isinstance(data, dict):
            n = max([u.get("order", 0) for p, u in data.items() if p.startswith("unknowns/") and isinstance(u, dict) and isinstance(u.get("order", 0), (int, float))] or [0])
            for i, (key, name, q, guess) in enumerate([x for x in dark if x[0] in DARK], 1):
                # 自分の言葉で書き直したいときは、同じパスで board.json に書いておく
                data.setdefault(f"unknowns/ask-{key}" + (f"{i}" if key == "more" else ""),
                                {"order": n + i, "title": name, "text": DARK[key], "next": NEXT[key], **({"assume": guess, "assumed": True} if guess else {}), "resolved": False})
    if isinstance(data, dict):
        for p, d in data.items():
            if isinstance(d, dict):
                if p.startswith(("todos/", "decisions/", "waits/")):
                    d.setdefault("status", "open")
                if p.startswith(("todos/", "waits/")):
                    d.setdefault("done", False)
                if p.startswith("unknowns/"):
                    d.setdefault("resolved", False)
    err, warn = rules.check(data, today)
    tell(err, [] if sample else warn)
    if err:
        return 1
    out = pathlib.Path(out).resolve()
    put(out, data["board/main"]["name"] + "｜すぐやる" + ("（見本）" if sample else ""))
    save(out / "board.json", data)
    batches(out, [("set", p, d, None) for p, d in data.items() if p != MARK] + [("set", MARK, screen(), None)])
    print(f"書いたあと：9つの集まりを読み、pull に --same \"{out / 'board.json'}\" を付けて確かめる")
    return 0


def put(out, title):
    """題を入れたページを置き、出すのに要るものを並べる"""
    page = template()
    if page.count("<title>すぐやる</title>") != 1:
        raise Stop("assets/board.html の題が見つからない")
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page.replace("<title>すぐやる</title>", f"<title>{html.escape(title)}</title>"), encoding="utf-8")
    print(f"題：{title}")
    print(f"ページ：{out / 'index.html'}")
    print("宣言：" + json.dumps(CAPS))


def batches(out, ops):
    """書き込む中身を1件ずつファイルにし、db_write_files にそのまま渡す一覧を出す"""
    folder = pathlib.Path(out).resolve() / "write"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.json"):
        old.unlink()
    items = []
    for op, path, d, version in ops:
        f = folder / (path.replace("/", "-") + ".json")
        save(f, d)
        items.append({"op": op, "path": path, "file_path": str(f), **({} if version is None else {"ifVersion": version})})
    n = -(-len(items) // BATCH)
    for i in range(n):
        print(f"書き込み {i + 1}/{n}（db_write_files の files）：")
        print(json.dumps(items[i * BATCH:(i + 1) * BATCH], ensure_ascii=False))


def tell(err, warn):
    for e in err:
        print("直す：" + e)
    for w in warn:
        print("確認：" + w)


# ---- 画面の版 ----

def template():
    return (ROOT / "assets" / "board.html").read_text(encoding="utf-8")


def screen():
    """いまのスキルの画面の印。中身の印（id）も持つので、画面が変わらない版では入れ替えを勧めない"""
    f = ROOT / "VERSION"
    return {"version": f.read_text(encoding="utf-8").strip() if f.exists() else "", "id": hashlib.sha256(template().encode()).hexdigest()[:12]}


def mark(state):
    return state["docs"].get(MARK, {}).get("data") or {}


def newer(state):
    """手元のスキルより新しい版の画面が出ているか"""
    a, b = ([int(n) for n in re.findall(r"\d+", str(x.get("version")))] for x in (mark(state), screen()))
    return a > b


def old_form(state):
    """0.3.0までの画面が出ているか。waits/… を読めないので、待っている返事は board/main の waits に書く"""
    return not mark(state) and isinstance(state["docs"]["board/main"]["data"].get("waits"), list) and not any(p.startswith("waits/") for p in state["docs"])


def stale(state):
    """画面が古ければ、そのことと、することを並べる"""
    was, now = mark(state), screen()
    if was.get("id") == now["id"]:
        return []
    if newer(state):
        return ["## スキルが古い", f"ボードの画面は{was['version']}、このスキルは{now['version']}。画面は入れ替えず、スキルを新しくするよう本人に勧める"]
    out = ["## 画面が古い"]
    if was:
        out.append(f"ボードの画面は{was.get('version')}、このスキルは{now['version']}")
    else:
        out.append("画面の版の記録がない（版を記録する前のスキルで作ったか、入れ替えたボード）")
    if old_form(state):
        out.append("0.3.0までの画面。待っている返事は、入れ替えるまで前の形のまま書く（apply が行う）")
    elif not was and any(p.startswith("waits/") for p in state["docs"]):
        out.append("0.3.0までの画面なら、待っている返事が画面に出ていない（データは残っていて、入れ替えると出る）")
    return out + ["先に、画面の入れ替えを本人に勧める。書いた内容は残る。やり方は publish.md の「画面を新しくする」"]


def page(folder):
    """入れ替えるページと、版の記録を作る"""
    folder = pathlib.Path(folder)
    state = load(folder / "state.json")
    if newer(state):
        raise Stop(f"ボードの画面（{mark(state)['version']}）のほうが新しい。先にスキルを新しくする")
    out = (folder / "page").resolve()
    put(out, state["docs"]["board/main"]["data"]["name"] + "｜すぐやる")
    print("ページを同じArtifactに出してから、次を書き込む（先に書くと、古い画面のまま新しいと記録される）")
    batches(out, [("set", MARK, screen(), state["docs"].get(MARK, {}).get("version"))])
    print("書いたあと：読み直して pull と apply を動かす")
    return 0


# ---- 読む ----

def docs(pairs, base=""):
    given = {}
    for x in pairs:
        c, eq, f = x.partition("=")
        if not eq or c not in COLL or not f:
            raise Stop(f"「集まり=ファイル」の形にする：{x}（集まりは {' '.join(COLL)}、空なら =- ）")
        given[c] = f if f == "-" else os.path.join(base, f)
    lack = [c for c in COLL if c not in given]
    if lack:
        raise Stop(f"読んでいない集まりがある：{'、'.join(lack)}。中身が空なら「{lack[0]}=-」と書く")
    out = {}
    for c, f in given.items():
        if f == "-":
            continue
        for line in read(f).splitlines():
            if not line.strip():
                continue
            try:
                x = json.loads(line)
                out[f"{c}/{x['id']}"] = {"version": x["version"], "data": x["data"]}
            except (json.JSONDecodeError, KeyError, TypeError):
                raise Stop(f"{c} のファイルが、1行に1件の形（id・data・version）になっていない")
    if "board/main" not in out:
        raise Stop("board/main がない。ボードのURLが合っているか確かめる")
    return out


def pending(state):
    l = [(p[6:], x["data"]) for p, x in state["docs"].items() if p.startswith("inbox/") and x["data"].get("state") != "done"]
    return sorted(l, key=lambda x: (str(x[1].get("at", "")), x[0]))


def pull(folder, pairs, today, retry, same, base=""):
    folder = pathlib.Path(folder)
    state = {"docs": docs(pairs, base)}
    data = plain(state)
    if same:
        want = load(same)
        now = raw(state)
        bad = [p for p in {**want, **now} if want.get(p) != now.get(p)]
        if bad:
            raise Stop("書いたものと違う：" + "、".join(sorted(bad)))
        print(f"書いたとおり（{len(want)}件）")
    old = load(folder / "state.json") if retry else None
    if retry and not (folder / "patch.json").exists():
        raise Stop("やり直す patch.json がない")
    save(folder / "state.json", state)
    new = pending(state)
    if retry:
        moved = [p for p, d in data.items() if old["docs"].get(p, {}).get("data") != d]
        gone = [p for p in plain(old) if p not in data]
        print("前に読んだあと変わった所：" + ("、".join(moved + gone) or "なし"))
        late = [i for i, _ in new if i not in {k for k, _ in pending(old)}]
        if late:
            print("あとから届いた内容（反映したら patch.json の seen に足す）：" + "、".join(late))
    else:
        save(folder / "patch.json", {"set": {}, "log": [], "seen": [i for i, _ in new]})
    old_page = stale(state)
    if old_page:
        print("\n".join(old_page) + "\n")
    overview(data, today)
    inbox(state, new)
    err, warn = rules.check(data, today)
    warn = [w for w in warn if "期間に祝日がある" not in w and "updated が今日でない" not in w]  # 日程を作るときに見れば足りる、apply が直す
    if err or warn:
        print("\n## 点検")
        tell(err, warn)
    print(f"\n変更は {folder / 'patch.json'} に書く")
    return 0


def overview(data, today):
    m = data["board/main"]

    def by(x):
        d = days.parse(x)
        return f"（{days.show(d)}まで{'・期限切れ' if d < today else ''}）" if d else ""

    print(f"# {m.get('name', '')}（今日は{days.show(today)}）\nいまの状況：{m.get('headline', '')}")
    for p, w in data.items():
        if p.startswith("waits/") and not w.get("done"):
            print(f"待ち {p}｜{w.get('who')}｜{w.get('what')}{by(w.get('due'))}")
    live = [(rules.level(d, today), d.get("order") or 0, p, d) for p, d in data.items() if p.startswith(("todos/", "decisions/")) and not rules.finished(p, d)]
    for lv, _, p, d in sorted(live, key=lambda x: x[:3]):
        print(f"P{lv} {p}｜{d.get('kind') or ('判断' if p[0] == 'd' else '')}｜{d.get('title')}{by(d.get('due'))}")
    for p, d in data.items():
        if p.startswith("unknowns/") and not d.get("resolved"):
            print(f"不明 {p}｜{d.get('title')}{by(d.get('due'))}｜" + (f"仮で進行中：{d.get('assume')}" if d.get("assumed") else f"次：{d.get('next') or 'なし'}"))
        if p.startswith("plan/") and not d.get("done"):
            print(f"段取り {p}｜{d.get('name')}：{d.get('start')}〜{d.get('end') or d.get('start')}")


ENDS = ("done", "answer", "reopen", "decide", "assume")


def key(d):
    """同じボタンとみなす名前。戻したときは、もとの「できた」「返事が来た」と同じにする"""
    k = d.get("kind")
    return k if k != "reopen" else "answer" if str(d.get("path")).startswith("waits/") else "done"


def inbox(state, new):
    print(f"\n## 届いた内容（まだ反映していない{len(new)}件）")
    paths = list(dict.fromkeys(d.get("path") for _, d in new))
    for p in paths:
        mine = [(i, d) for i, d in new if d.get("path") == p]
        doc = state["docs"].get(p, {}).get("data")
        print(f"\n### {p}｜{doc.get('title') or doc.get('what') if doc else 'もうない項目'}")
        if doc and doc.get("threadId"):
            print(f"返信先のスレッド：{doc['threadId']}")
        # 同じボタンの押し直しは、最後の1回だけが有効
        last = {key(d): i for i, d in mine}
        for i, d in mine:
            k = d.get("kind")
            void = k in ENDS and last[key(d)] != i
            print(f"- {WORD.get(k, k)}{'（あとで押し直し）' if void else ''}{'（Claudeに届いていなかった）' if d.get('state') == 'saved' else ''}：{d.get('text')}")
            for a in d.get("files") or []:
                for x in a.get("items") or []:
                    print(f"  添付｜{x.get('name')}｜{x.get('type')}｜{x.get('id')}")
                if a.get("skip"):
                    print(f"  添付のうち渡せなかったもの｜{'、'.join(a['skip'])}")
        for k in dict.fromkeys(d.get("kind") for i, d in mine if i in last.values()):
            print(f"  見直す所（{WORD.get(k, k)}）：{(WAIT.get(k) if p.startswith('waits/') else None) or FIX.get(k, '')}")
    if any(d.get("files") for _, d in new):
        print("\n添付は、右端の番号を read_asset に渡して読んでから反映する（publish.md の「添付を読む」）")


# ---- 直す ----

def apply(folder, today):
    folder = pathlib.Path(folder)
    state, patch = load(folder / "state.json"), load(folder / "patch.json")
    docs_, new = state["docs"], dict(pending(state))
    if not isinstance(patch, dict) or set(patch) - {"set", "log", "seen"}:
        raise Stop("patch.json に使えるのは set・log・seen だけ")
    sets, log, seen = patch.get("set", {}), patch.get("log", []), patch.get("seen", [])
    if not isinstance(sets, dict) or not isinstance(log, list) or not isinstance(seen, list) or not all(isinstance(s, str) and s for s in seen):
        raise Stop("patch.json は set を { }、log と seen を [ ] にする（seen の中身は文字）")
    log = [{"text": x} if isinstance(x, str) else x for x in log]
    if any(not isinstance(x, dict) or set(x) - {"text", "why"} or not x.get("text") or not all(isinstance(v, str) for v in x.values()) for x in log):
        raise Stop("patch.json の log は、文字か {\"text\": \"…\", \"why\": \"…\"} で書く")
    strange = [i for i in seen if f"inbox/{i}" not in docs_]
    if strange:
        raise Stop(f"seen にない番号がある：{'、'.join(strange)}")
    before, was = plain(state), raw(state)  # before は、前の版の waits を1件ずつに分けたもの
    after = json.loads(json.dumps(before))
    diff, drop = {}, []
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for path, d in sets.items():
        if path.startswith(rules.SKIP) or path == "log/main":
            raise Stop(f"{path} は patch.json の set に書かない（記録は log、反映済みは seen）")
        if d is None:
            if path not in before or path.partition("/")[0] not in rules.HEAD:
                raise Stop(f"{path} は消せない")
            if path in docs_:
                drop.append(path)
            del after[path]
            continue
        if not isinstance(d, dict) or any(k in OWN for k in d):
            raise Stop(f"{path}: {'・'.join(OWN)} は自動で入るので書かない")
        diff[path] = dict(d)
    todo = {}
    for i in seen:
        if i in new:
            todo.setdefault(new[i].get("path"), []).append(new[i])
    for path in list(diff) + [p for p in todo if p in after and p not in diff]:
        d, old = diff.setdefault(path, {}), before.get(path)
        full = {**(old or {}), **d}
        if path.startswith(("todos/", "waits/")):
            if old is None:
                full["done"] = d.setdefault("done", False)
            if d.get("done") and not (old or {}).get("done"):
                d["doneAt"] = now
        if path.startswith("decisions/") and d.get("choice") and d["choice"] != (old or {}).get("choice"):
            d["decidedAt"] = now
        if path.startswith("unknowns/") and old is None:
            d.setdefault("resolved", False)
        # 頼まれて作り終えたボタンは片付ける
        asked = "\n".join(x.get("text", "") for x in todo.get(path, []) if x.get("kind") == "request")
        if asked and path.startswith("todos/") and "asks" not in d and (d.get("reply") or d.get("link")):
            d["asks"] = [a for a in full.get("asks") or [] if a["text"] not in asked]
        if path.startswith("unknowns/") and "status" not in d and (d.get("reply") or path in todo):
            d["status"] = "waiting" if d.get("reply") else "done" if full.get("resolved") else "open"
        if path.startswith(("todos/", "decisions/", "waits/")) and "status" not in d:
            if d.get("reply"):
                d["status"] = "waiting"
            elif path in todo or d.get("done") or d.get("choice") or old is None:
                d["status"] = "done" if full.get("done") or path[0] == "d" and full.get("choice") else "open"
    changed = bool(sets or log)
    if changed:
        diff.setdefault("board/main", {})["updated"] = today.isoformat()
    if log:
        diff["log/main"] = {"items": (before.get("log/main", {}).get("items") or []) + [{"at": f"{today.month}/{today.day}", **x} for x in log]}
    if old_form(state):
        # 古い画面から待っている返事が消えないよう、前の形のまま書く
        mine = {p: {**after.get(p, {}), **diff.pop(p, {})} for p in dict.fromkeys([*after, *diff]) if p.startswith("waits/")}
        for p in mine:
            after.pop(p, None)
        if any(p.startswith("waits/") for p in sets):
            rows = sorted((w for w in mine.values() if not w.get("done")), key=lambda w: w.get("order") or 0)
            diff.setdefault("board/main", {})["waits"] = [{k: w[k] for k in ("who", "what", "due", "next", "link", "linkLabel") if w.get(k)} for w in rows]
    elif "waits" in was["board/main"]:
        diff.setdefault("board/main", {})["waits"] = None
        for path in before:
            if path not in was and path in after:
                diff[path] = {**before[path], **diff.get(path, {})}
    ops = []
    for path, d in diff.items():
        old = was.get(path)
        d = {k: v for k, v in d.items() if (old or {}).get(k) != v}  # 変わる項目だけを書く
        if not d:
            continue
        after[path] = {k: v for k, v in {**(old or {}), **d}.items() if v is not None}
        if old is None:
            ops.append(("set", path, after[path], None))
        else:
            ops.append(("update", path, {k: {"__delete__": True} if v is None else v for k, v in d.items()}, docs_[path]["version"]))
    err, warn = rules.check(rules.modern(after), today)
    err0, warn0 = rules.check(before, today)
    warn = [w for w in warn if w not in warn0]
    if old_form(state) and any(p.startswith("waits/") and d and (d.get("done") or d.get("reply")) for p, d in sets.items()):
        warn.append("古い画面なので、終わった待ちと、待ちへの reply は残らない。残すことは log に書く")
    big = [x for l in todo.values() for x in l if x.get("kind") in ("done", "decide", "assume")]
    if big and "headline" not in sets.get("board/main", {}):
        warn.append(f"いまの状況は「{before['board/main'].get('headline')}」のままでよいか")
    if big and not log:
        warn.append("作業記録（log）が空")
    got = [p for p, l in todo.items() if p.startswith("waits/") and l[-1].get("kind") == "answer"]
    if got and not any(p.startswith(("todos/", "decisions/")) and d for p, d in sets.items()):
        warn.append(f"{'、'.join(got)}: 返事が来たのに、やることも判断も足していない。次にすることがないなら、そう reply に書く")
    warn += [f"{p}: 返事を受けて、次に何をするかの reply がない" for p in got if not sets.get(p, {}).get("reply")]
    for path, l in todo.items():
        if any(x.get("kind") in ("ask", "request") for x in l) and path in after and not any(k in sets.get(path, {}) for k in ("reply", "link", "how", "copies", "assume")):
            warn.append(f"{path}: 聞かれたこと、頼まれたことに、ボード上の返答がない")
        if any(x.get("kind") == "found" for x in l) and path in after and not any(k in sets.get(path, {}) for k in ("resolved", "reply", "next")):
            warn.append(f"{path}: 届いた返事で分かったなら resolved、まだなら next か reply を書く")
    left = [i for i in new if i not in seen]
    if left:
        warn.append(f"反映していない内容が{len(left)}件残る（{'、'.join(left)}）")
    tell([e + ("（前からある。patch.json で一緒に直す）" if e in err0 else "") for e in err], warn)
    if err:
        return 1
    ops += [("update", f"inbox/{i}", {"state": "done"}, docs_[f"inbox/{i}"]["version"]) for i in seen if i in new]
    if not ops and not drop:
        print("変わる所はない")
        return 0
    batches(folder, ops)
    if drop:
        print("消す（db_write の ops）：")
        print(json.dumps([{"op": "delete", "path": p, "ifVersion": docs_[p]["version"]} for p in drop], ensure_ascii=False))
    for path in todo:
        t = docs_.get(path, {}).get("data", {}).get("threadId")
        if t:
            print(f"コメントで呼ばれたなら、返信するスレッド：{t}（{path}）")
    print("版が違うと言われたら：読み直して pull に --retry を付け、もう一度 apply")
    return 0
