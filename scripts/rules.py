"""ボードのデータの点検。直すもの（err）と、読んで判断するもの（warn）に分けて返す"""
import datetime, difflib, json, re, unicodedata

import days

STATUS = ("open", "working", "waiting", "done")
KINDS = ("連絡", "作業", "確認")
BOTH = "order title due p status done reply replyLink replyLinkLabel threadId"
# 使える項目。ここにないものは画面に出ないので、打ち間違いとして止める
KEYS = {
    "board/main": "name headline updated summary about extras",
    "log/main": "items",
    "todos": BOTH + " kind who warn how copies checks link linkLabel asks verify doneAt",
    "decisions": BOTH + " body axis options why choice note decidedAt",
    "waits": "order who what due next link linkLabel done doneAt status reply replyLink replyLinkLabel threadId",
    "unknowns": "order title text who due resolved next copies link linkLabel assume assumed status reply replyLink replyLinkLabel threadId",
    "plan": "order name start end who mine maybe done note milestone",
}
# 並びの項目。str は文字だけの並び、組は（要る項目, なくてもよい項目）
LIST = {
    "board/main": {"about": ("k", "v links"), "extras": ("t rows", "lead")},
    "todos": {"how": str, "checks": str, "copies": ("k v", ""), "asks": ("label text", "")},
    "decisions": {"options": ("id label", "text rec"), "axis": str},
    "unknowns": {"copies": ("k v", "")},
    "log/main": {"items": ("at text", "why")},
}
# 概要の固定の項目。board.html の ABOUT と同じにする（試験で見比べる）。これ以外の k は画面で「備考」にまとまる
ABOUT = ("目的", "完了条件", "期限", "成果物", "関連資料URL", "関連Slackチャンネル", "関連GitHubリポ")
# 前の版で作ったボードの項目名。画面では新しい名前で出る
ONCE = {"完了の条件": "完了条件", "資料": "関連資料URL", "関連資料": "関連資料URL", "関連チャンネル": "関連Slackチャンネル"}
SUB = {"links": ("label link", ""), "rows": ("k", "v links")}
HEAD = {"todos": "title", "decisions": "title", "waits": "what", "unknowns": "title", "plan": "name"}
SKIP = ("drafts/", "inbox/", "prefs/")


def names(path, d, allowed):
    out = []
    for k in d:
        if k not in allowed:
            hit = difflib.get_close_matches(k, allowed, 1)
            out.append(f"{path}: {k} という項目はない" + (f"（{hit[0]} のことか）" if hit else ""))
    return out


def shape(path, d, rules):
    """並びの形が違う項目を挙げる"""
    out = []
    for k, need in rules.items():
        v = d.get(k)
        if v is None:
            continue
        if not isinstance(v, list):
            out.append(f"{path}: {k} は [ ] の並びにする")
        elif need is str:
            if not all(isinstance(x, str) for x in v):
                out.append(f"{path}: {k} の中身は文字だけにする")
        else:
            must, may = need[0].split(), need[1].split()
            for i, x in enumerate(v):
                if not isinstance(x, dict):
                    out.append(f"{path}: {k}[{i}] は {{ }} の形にする")
                    continue
                out += [f"{path}: {k}[{i}] に {n} がない" for n in must if x.get(n) in (None, "")]
                out += names(f"{path} {k}[{i}]", x, must + may)
                out += shape(f"{path} {k}[{i}]", x, {s: SUB[s] for s in SUB if s in x})
    return out


def strings(d, key=""):
    """入れ子も含めて、(項目名, 文字) をすべて取り出す"""
    if isinstance(d, dict):
        for k, v in d.items():
            yield from strings(v, k)
    elif isinstance(d, list):
        for v in d:
            yield from strings(v, key)
    elif isinstance(d, str):
        yield key, d


def level(d, today):
    """P0〜P2。board.html の level と同じ決まり"""
    due, p = days.parse(d.get("due")), d.get("p")
    own = p if p in (0, 1, 2) else (2 if due is None else 9)
    left = 9 if due is None else (due - today).days
    return min(own, 0 if left <= 0 else 1 if left <= 7 else 2)


def finished(path, d):
    if path.startswith(("todos/", "waits/")):
        return bool(d.get("done"))
    return d.get("status") == "done" or d.get("status") == "waiting" and bool(d.get("choice"))


def modern(data):
    """前の版の board/main の waits を、1件ずつの waits/w01 … に移した写しを返す"""
    old = data.get("board/main") if isinstance(data, dict) else None
    if not isinstance(old, dict) or not isinstance(old.get("waits"), list):
        return data
    out = {**data, "board/main": {k: v for k, v in old.items() if k != "waits"}}
    n = 0
    for w in old["waits"]:
        n += 1
        while f"waits/w{n:02}" in data:
            n += 1
        out[f"waits/w{n:02}"] = {"order": n, "done": False, "status": "open", **w} if isinstance(w, dict) else w
    return out


def check(data, today=None):
    today = today or datetime.date.today()
    if not isinstance(data, dict):
        return ["全体を「パス：中身」の { } にする"], []
    err, warn = [], []
    for path, d in data.items():
        if path.startswith(SKIP):
            continue
        c, _, i = path.partition("/")
        key = path if path in KEYS else c
        if key not in KEYS or path != key and not re.fullmatch(r"[A-Za-z0-9_-]+", i):
            err.append(f"{path}: 使えないパス")
        elif not isinstance(d, dict):
            err.append(f"{path}: 中身を {{ }} の形にする")
        else:
            err += names(path, d, KEYS[key].split()) + shape(path, d, LIST.get(key, {}))
            for k, v in d.items():
                if k in ("due", "start", "end", "updated") and v and not days.parse(v):
                    err.append(f"{path}: {k} は実在する日付を YYYY-MM-DD で書く")
                if k in ("done", "verify", "resolved", "assumed", "mine", "maybe", "milestone") and not isinstance(v, bool):
                    err.append(f"{path}: {k} は true か false")
                if k not in LIST.get(key, {}) and k not in ("order", "p") and isinstance(v, (int, float, list, dict)) and not isinstance(v, bool):
                    err.append(f"{path}: {k} は文字で書く")
    if err:
        return err, warn  # 形が違うと、この先は確かめられない

    main = data.get("board/main", {})
    for k in ("name", "headline", "updated", "about"):
        if not main.get(k):
            err.append(f"board/main: {k} がない")
    if "log/main" not in data:
        err.append("log/main がない（空なら items を [] にする）")
    base = days.parse(main.get("updated")) or today
    if base > today:
        err.append("board/main: updated が今日より先")
    elif base < today:
        warn.append(f"board/main: updated が今日でない（{main['updated']}）")
    head = main.get("headline", "")
    if len(head) > 60 or head.count("。") > 1:
        warn.append(f"board/main: headline が長い（{len(head)}字）。1文で言い切る")
    have = [ONCE.get(x["k"], x["k"]) for x in main.get("about", []) if x.get("v") or x.get("links")]
    lack = [k for k in ABOUT if k not in have]
    if lack:
        warn.append(f"概要の「{'」「'.join(lack)}」が空で、「未記入」と出る。材料から書き、ないと分かっているものは「なし」と書く。分からないものは next と一緒に unknowns に入れる")
    for k in ABOUT:
        if have.count(k) > 1:
            warn.append(f"概要の「{k}」が{have.count(k)}つある。1つにまとめる")
    for x in main.get("about", []) + [r for e in main.get("extras", []) for r in e["rows"]]:
        for l in x.get("links", []):
            if re.search(r"を(開く|見る)$", l["label"]):
                warn.append(f"board/main: リンク名「{l['label']}」は名前だけにする")

    live, stones = [], 0
    for path, d in data.items():
        c = path.partition("/")[0]
        if c not in HEAD:
            continue
        if not d.get(HEAD[c]):
            err.append(f"{path}: {HEAD[c]} がない")
        if isinstance(d.get("order"), bool) or not isinstance(d.get("order"), (int, float)):
            err.append(f"{path}: order（数字）がない")
        if c in ("todos", "decisions", "waits"):
            if d.get("status", "open") not in STATUS:
                err.append(f"{path}: status は {' / '.join(STATUS)} のどれか")
            if "p" in d and (isinstance(d["p"], bool) or d["p"] not in (0, 1, 2)):
                err.append(f"{path}: p は 0・1・2 の数字")
            if d.get("status") == "waiting" and not d.get("reply"):
                err.append(f"{path}: 「返答あり」（waiting）なのに reply が空")
        if c == "waits":
            if not d.get("who"):
                err.append(f"{path}: who がない")
            if not d.get("done"):
                due = days.parse(d.get("due"))
                if due and due < today:
                    warn.append(f"{path}: 待っている返事「{d.get('what')}」が期限切れ。来ていれば done を true にし、来ていなければ催促をやることに足す")
                if not d.get("next"):
                    warn.append(f"{path}: 返事が来たあとにすること（next）が空")
        if c in ("todos", "decisions"):
            if len(d.get("asks", [])) > 2:
                warn.append(f"{path}: Claudeに頼むボタンは2個までにする")
            if not finished(path, d):
                live.append((path, d))
                if not d.get("due") and d.get("p") is None:
                    warn.append(f"{path}: due も p もないので「数週間以内」に入る")
        if c == "unknowns":
            if d.get("status", "open") not in STATUS:
                err.append(f"{path}: status は {' / '.join(STATUS)} のどれか")
            if d.get("status") == "waiting" and not d.get("reply"):
                err.append(f"{path}: 「返答あり」（waiting）なのに reply が空")
            if d.get("assumed") and not d.get("assume"):
                err.append(f"{path}: 仮で進めている（assumed）のに、仮の答え（assume）が空")
            if not d.get("resolved"):
                due = days.parse(d.get("due"))
                if not d.get("next"):
                    warn.append(f"{path}: 分からないままで終わっている。次にすること（next）を書く")
                elif not re.search(r"[うくぐすつぬぶむる]$", d["next"]):
                    warn.append(f"{path}: 次にすること「{d['next']}」が動詞で終わっていない")
                if due and due < today and not d.get("assumed"):
                    warn.append(f"まだ分からないこと「{d.get('title')}」の期限が過ぎた。催促をやることに足すか、仮の答え（assume）で進めるかを本人に聞く")
        if c == "todos":
            if d.get("kind") not in (None, *KINDS):
                err.append(f"{path}: kind は {' / '.join(KINDS)} のどれか")
            if not d.get("done"):
                if not d.get("kind"):
                    warn.append(f"{path}: 用事の種類（kind）がない")
                if not any(d.get(k) for k in ("how", "asks", "link", "copies")):
                    warn.append(f"{path}: 何をすればよいか（how / copies / link / asks）が空")
                if d.get("title") and not re.search(r"[うくぐすつぬぶむる]$", d["title"]):
                    warn.append(f"{path}: 題「{d['title']}」が動詞で終わっていない")
        if c == "decisions":
            opts = d.get("options", [])
            ids = [o["id"] for o in opts]
            if len(set(ids)) != len(ids):
                err.append(f"{path}: 選択肢の id が重なっている")
            if d.get("choice") and d["choice"] not in ids:
                err.append(f"{path}: 選んだもの（{d['choice']}）が選択肢にない")
            if d.get("status") == "done" and not d.get("choice"):
                err.append(f"{path}: 決定済みなのに、選んだもの（choice）がない")
            if not 2 <= len(opts) <= 4:
                warn.append(f"{path}: 選択肢は2〜4個にする")
            if sum(bool(o.get("rec")) for o in opts) != 1:
                warn.append(f"{path}: おすすめ（rec）は1つにする")
            if not d.get("axis") and not finished(path, d):
                warn.append(f"{path}: 選ぶときの軸（axis）がない")
        if c == "plan":
            a, b = days.parse(d.get("start")), days.parse(d.get("end"))
            if d.get("milestone"):
                stones += 1
                if not a:
                    err.append(f"{path}: 節目には start が要る")
                elif b and a != b:
                    err.append(f"{path}: 節目は1日だけにする（end は省くか start と同じ）")
            elif not a or not b:
                err.append(f"{path}: start と end が要る")
            elif a > b:
                err.append(f"{path}: start が end より後")
            elif not d.get("done") and not d.get("mine") and (b - a).days <= 31 and days.FIRST <= a.year <= b.year <= days.LAST:
                off = [x for x in days.off_days(a, b) if x.partition("（")[0] not in d.get("note", "")]
                if off:
                    warn.append(f"{path}: 期間に祝日がある（{'、'.join(off)}）。図には帯で出るので note には書かない。日数に響くなら期間を見直す")
    if len(live) > 12:
        warn.append(f"未完了のやることと判断が{len(live)}件ある。まとめるか、先のものを段取りに移す")
    if stones > 4:
        warn.append(f"節目が{stones}個ある。4個までにする")
    seen = {}
    for path, d in live:
        k = (level(d, today), d.get("order"))
        if k in seen:
            warn.append(f"{path}: 並び順（order）が {seen[k]} と同じ")
        seen[k] = path
    if not any(p.startswith("plan/") for p in data):
        warn.append("plan/* がないので「段取り」が表示されない")
    e, w = words({p: d for p, d in data.items() if not p.startswith(SKIP)}, base)
    return err + e, warn + w


def words(data, base):
    """文章の中の、リンク・日付・個人情報・認証情報らしいもの"""
    err, warn = [], []
    for path, d in data.items():
        for k, s in strings(d):
            if k in ("link", "replyLink"):
                if s and not re.fullmatch(r"https://\S+", s):
                    err.append(f"{path}: リンクは https:// で始める（{s}）")
                continue
            if re.search(r"\\u[0-9a-fA-F]{4}", s):
                err.append(f"{path}: {k} に文字コード（\\u…）が残っている。日本語で書く")
            if k in ("due", "start", "end", "updated", "doneAt", "decidedAt", "threadId", "id"):
                continue
            for m in days.TEXT.finditer(re.sub(r"https://\S+", "", s)):
                day = days.near(m, base)
                if m[4]:
                    if not day:
                        err.append(f"{path}: {k} の「{m[0]}」は存在しない日付")
                    elif days.WEEK[day.weekday()] != m[4]:
                        err.append(f"{path}: {k} の「{m[0]}」は曜日が違う。{day.year}年なら{days.show(day)}")
                elif not day and 1 <= int(m[2]) <= 12 and 28 < int(m[3]) <= 31:
                    warn.append(f"{path}: {k} の「{m[0]}」は、日付なら存在しない日")
    # 全角の数字や記号も同じように見る。リンクの中の数字は電話番号とみなさない
    text = unicodedata.normalize("NFKC", json.dumps(data, ensure_ascii=False))
    mails = re.findall(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)", text)
    if any(not re.fullmatch(r"(?:.+\.)?example\.(?:com|org|net)", m) for m in mails):
        warn.append("メールアドレスらしい文字列がある。載せてよいか確かめる")
    plain = re.sub(r"https://[^\s\"]+", "", text)
    if re.search(r"(?<![\d-])0\d{1,4}[-\s(]\d{1,4}[-\s)]\d{3,4}(?![\d-])|(?<!\d)0\d{9,10}(?!\d)", plain):
        warn.append("電話番号らしい文字列がある。載せてよいか確かめる")
    bare = re.search(r"(?<![A-Za-z])(PR|Issue) ?(\d+)", plain)
    if bare:
        warn.append(f"「{bare[0]}」の番号に # を付ける（{bare[1]} #{bare[2]}）")
    if re.search(r"(?:パスワード|password|暗証番号|API ?キー|api[_ ]?key)\s*(?:は|が|[:=])\s*[\x21-\x7e]{4,}", plain, re.I):
        warn.append("パスワードやAPIキーの値らしい文字列がある。値は消し、場所だけを書く")
    role = r"(?:[者方客皆位社店屋係長当手業元先生徒]|担当)$"
    who = {m[0] for m in re.finditer(r"([一-龥々]{1,4})(?:さん|(?<![仕模同多異])様|氏)(?![一-龥])", plain) if not re.search(role, m[1])}
    if who:
        warn.append(f"人の名前らしい文字列がある（{'、'.join(sorted(who)[:3])}）。役割の言い方に変える")
    return err, warn
