"""データまわりの試験。python -m unittest discover -s tests で、画面の試験と一緒に動く"""
import contextlib, copy, datetime, io, json, pathlib, re, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True
import board, days, rules, sync

TODAY = datetime.date(2027, 1, 12)
SAMPLE = json.loads((ROOT / "references" / "sample-board.json").read_text(encoding="utf-8"))
OWN = rules.check(SAMPLE, TODAY)[1]  # 見本にもともと出る「確認」


def quiet(f, *a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = f(*a)
    return code, out.getvalue()


class Days(unittest.TestCase):
    def test_内閣府の一覧と同じ(self):
        want = {2026: "1/1 1/12 2/11 2/23 3/20 4/29 5/3 5/4 5/5 5/6 7/20 8/11 9/21 9/22 9/23 10/12 11/3 11/23",
                2027: "1/1 1/11 2/11 2/23 3/21 3/22 4/29 5/3 5/4 5/5 7/19 8/11 9/20 9/23 10/11 11/3 11/23"}
        for y, l in want.items():
            self.assertEqual(" ".join(f"{d.month}/{d.day}" for d in sorted(days.holidays(y))), l)

    def test_営業日を祝日込みで数える(self):
        out = "\n".join(days.report("2027-02-26", -3, TODAY))
        self.assertIn("2/19（金）までに送る（2027-02-19）", out)
        self.assertIn("2/22（月）までに送る（2027-02-22）", out)
        self.assertIn("2/23（火）天皇誕生日", out)
        self.assertEqual(days.shift(datetime.date(2027, 2, 19), 3), datetime.date(2027, 2, 25))

    def test_締切が休みの日(self):
        out = days.report("2027-02-28", -1, TODAY)
        self.assertEqual(out[0], "2/28（日）：土日")
        self.assertEqual(sum("2/25（木）までに送る" in x for x in out), 2)


class Check(unittest.TestCase):
    """わざと入れた間違いを、必ず見つける"""

    def find(self, where, text, change):
        d = copy.deepcopy(SAMPLE)
        change(d)
        err, warn = rules.check(d, TODAY)
        got = err if where == "直す" else [w for w in warn if w not in OWN]
        self.assertTrue(any(text in x for x in got), f"見逃し：{text} / {err} {warn}")

    def test_見本に直す所はない(self):
        self.assertEqual(rules.check(SAMPLE, TODAY)[0], [])
        self.assertTrue(all("祝日" in w for w in OWN), OWN)

    def test_直すもの(self):
        T, B, X = "todos/t01", "board/main", "decisions/d01"
        for text, change in [
            ("曜日が違う", lambda d: d[T].update(warn="1/14（火）までに返事")),
            ("存在しない日付", lambda d: d[T].update(warn="2/30（火）までに返事")),
            ("duee という項目はない（due のことか）", lambda d: d[T].update(duee="2027-01-20")),
            ("linkLable という項目はない", lambda d: d[T].update(linkLable="x")),
            ("note という項目はない", lambda d: d[B]["about"][4]["links"][0].update(note="x")),
            ("linkLabel という項目はない", lambda d: d[B]["about"].append({"k": "資料", "link": "https://example.com", "linkLabel": "開く"})),
            ("選択肢にない", lambda d: d[X].update(choice="zzz", status="done")),
            ("選んだもの（choice）がない", lambda d: d[X].update(status="done")),
            ("reply が空", lambda d: d[T].update(done=True, status="waiting")),
            ("who がない", lambda d: d["waits/w01"].pop("who")),
            ("waits という項目はない", lambda d: d[B].update(waits=[])),
            ("今日より先", lambda d: d[B].update(updated="2027-02-01")),
            ("文字コード", lambda d: d[T].update(title="\\u4f1a場に電話する")),
            ("実在する日付", lambda d: d[T].update(due="2027-02-30")),
            ("https://", lambda d: d[T].update(link="http://example.com/a")),
            ("flow という項目はない", lambda d: d[B].update(flow=["企画"])),
            ("true か false", lambda d: d[T].update(done="false")),
            ("0・1・2", lambda d: d[T].update(p="P0") or d[T].update(p=5)),
            ("文字で書く", lambda d: d[T].update(title=["x"])),
            ("並びにする", lambda d: d[T].update(how="電話する")),
            ("k がない", lambda d: d[B].update(extras=[{"t": "費用", "rows": [{"v": "b"}]}])),
            ("使えないパス", lambda d: d.update({"todo/t1": {}})),
            ("end より後", lambda d: d["plan/p01"].update(start="2027-03-01")),
        ]:
            with self.subTest(text):
                self.find("直す", text, change)

    def test_読んで判断するもの(self):
        T, B = "todos/t01", "board/main"
        for text, change in [
            ("節目が", lambda d: d.update({f"plan/m{i}": {"order": 9 + i, "name": "x", "start": "2027-02-01", "milestone": True} for i in range(5)})),
            ("名前だけにする", lambda d: d[B]["about"][4]["links"][0].update(label="企画書を開く")),
            ("概要の「目的」「関連GitHubリポ」が空", lambda d: d[B].update(about=[x for x in d[B]["about"] if x["k"] not in ("目的", "関連GitHubリポ")])),
            ("概要の「完了条件」が2つある", lambda d: d[B]["about"].append({"k": "完了の条件", "v": "x"})),
            ("期限切れ", lambda d: d["waits/w01"].update(due="2027-01-04")),
            ("来たあとにすること", lambda d: d["waits/w01"].pop("next")),
            ("今日でない", lambda d: d[B].update(updated="2027-01-11")),
            ("headline が長い", lambda d: d[B].update(headline="あ" * 61)),
            ("動詞で終わっていない", lambda d: d[T].update(title="会場への電話の件")),
            ("並び順", lambda d: d["todos/t02"].update(order=1)),
            ("人の名前らしい", lambda d: d[T].update(title="架空さんに電話する")),
            ("番号に # を付ける", lambda d: d[T].update(title="架空のPR 12を見る")),
            ("存在しない日", lambda d: d[T].update(warn="2/30までに返事")),
            ("メールアドレス", lambda d: d[T].update(how=["a@mihon.invalid"])),
            ("電話番号", lambda d: d[T].update(how=["０９０ １２３４ ５６７８"])),
            ("パスワード", lambda d: d[T].update(how=["パスワードは MIHON-0000"])),
        ]:
            with self.subTest(text):
                self.find("確認", text, change)

    def test_間違いでないものは通す(self):
        d = copy.deepcopy(SAMPLE)
        d["todos/t01"]["how"] = ["2027-01-12に14:00〜16:00、受付番号 1024", "24/7で受付。1/2の大きさに切る", "担当者さん、お客様、業者さんに伝える", "2/11（木・祝）は休み", "用紙の仕様、空模様", "PR #12とIssue #7を見る"]
        self.assertEqual(rules.check(d, TODAY), ([], OWN))


class Intake(unittest.TestCase):
    def test_聞くことは5問まで(self):
        ask, sure, dark = sync.intake({})
        self.assertEqual((len(ask), sure, dark), (5, [], []))
        code, out = quiet(sync.show_intake, {"more": {"部数は？": ""}})
        self.assertEqual(code, 0)
        self.assertIn("5問", out)
        self.assertIn("残り1問は聞かず", out)

    def test_材料から分かったことは聞かない(self):
        ask, sure, _ = sync.intake({"goal": "配り終える", "deadline": {"guess": "2/17"}, "now": "不明", "role": "全部決められる", "sources": "なし"})
        self.assertEqual((ask, sure), ([], [("相手と期限", "2/17")]))

    def test_このまま作ってと言われたら聞かない(self):
        ask, sure, dark = sync.intake({"goal": "配り終える", "now": {"guess": "印刷待ち"}, "go": True})
        self.assertEqual((ask, sure, len(dark)), ([], [], 4))


class Cloud:
    """データベースのまね。版が合わない書き込みは、全部やめる"""

    def __init__(self, folder):
        self.dir, self.docs = pathlib.Path(folder), {}

    def write(self, out):
        lists = [json.loads(l) for l in out.splitlines() if l.startswith("[{")]
        for items in lists:
            for x in items:
                if x.get("ifVersion") != self.docs.get(x["path"], {}).get("version"):
                    raise RuntimeError("version_mismatch")
            for x in items:
                now = self.docs.get(x["path"], {"version": 0, "data": {}})
                if x["op"] == "delete":
                    del self.docs[x["path"]]
                    continue
                d = json.loads(pathlib.Path(x["file_path"]).read_text(encoding="utf-8"))
                m = d if x["op"] == "set" else {k: v for k, v in {**now["data"], **d}.items() if v != {"__delete__": True}}
                self.docs[x["path"]] = {"version": now["version"] + 1, "data": m}

    def press(self, i, path, kind, text, state="sent", files=None, **data):
        self.docs[f"inbox/{i}"] = {"version": 1, "data": {"path": path, "kind": kind, "text": text, "at": i, "state": state, **({"files": files} if files else {})}}
        x = self.docs[path]
        self.docs[path] = {"version": x["version"] + 1, "data": {**x["data"], **data}}

    def pull(self, **k):
        pairs = []
        for c in sync.COLL:
            rows = [json.dumps({"notice": "", "id": p.split("/")[1], **x}) for p, x in self.docs.items() if p.startswith(c + "/")]
            f = self.dir / f"{c}.txt"
            f.write_text("\n".join(rows), encoding="utf-8")
            pairs.append(f"{c}={f if rows else '-'}")
        return quiet(sync.pull, self.dir, pairs, TODAY, k.get("retry", False), k.get("same"))

    def patch(self, **p):
        f = self.dir / "patch.json"
        f.write_text(json.dumps({**json.loads(f.read_text(encoding="utf-8")), **p}, ensure_ascii=False), encoding="utf-8")
        return quiet(sync.apply, self.dir, TODAY)

    def __getitem__(self, p):
        return self.docs[p]["data"]


class RoundTrip(unittest.TestCase):
    """作る→押す→読む→直す→書く、を通しで"""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = pathlib.Path(t.name)
        (self.dir / "in.json").write_text(json.dumps(SAMPLE), encoding="utf-8")
        (self.dir / "intake.json").write_text(json.dumps({"goal": "開く", "deadline": "2/20", "now": "会場待ち", "role": "不明", "sources": "なし"}), encoding="utf-8")
        self.c = Cloud(self.dir)
        code, out = quiet(sync.start, self.dir / "in.json", self.dir / "intake.json", self.dir / "out", TODAY, False)
        self.assertEqual(code, 0, out)
        self.c.write(out)

    def test_作ったものが書いたとおりで_聞けなかったことが載る(self):
        code, out = self.c.pull(same=self.dir / "out" / "board.json")
        self.assertEqual(code, 0)
        self.assertIn("書いたとおり", out)
        self.assertEqual(self.c["unknowns/ask-role"]["title"], "役割と決める人")
        self.assertTrue(self.c["unknowns/ask-role"]["next"])
        self.assertIn("<title>公開講座の開催準備｜すぐやる</title>", (self.dir / "out" / "index.html").read_text(encoding="utf-8"))

    def test_質問が残っていたら作らない(self):
        (self.dir / "intake.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(sync.Stop):
            sync.start(self.dir / "in.json", self.dir / "intake.json", self.dir / "out", TODAY, False)

    def test_押された内容を反映する(self):
        c = self.c
        c.press("1", "todos/t01", "done", "【できた】1", done=True, status="open", threadId="T1")
        c.press("2", "todos/t01", "reopen", "【未完了】", done=False)
        c.press("3", "todos/t01", "done", "【できた】取れない", "saved", done=True)
        c.press("4", "decisions/d01", "decide", "【判断】オンライン", choice="online", status="open", note="録画する")
        c.press("5", "todos/t03", "request", "【依頼】" + SAMPLE["todos/t03"]["asks"][0]["text"])
        code, out = c.pull()
        self.assertEqual(out.count("（あとで押し直し）"), 2)
        self.assertIn("（Claudeに届いていなかった）", out)
        self.assertIn("返信先のスレッド：T1", out)
        code, out = c.patch(set={"todos/t03": {"link": "https://example.com/draft", "linkLabel": "下書き"}, "todos/t09": {"order": 9, "title": "講師に連絡する", "kind": "連絡", "due": "2027-01-15", "how": ["送る"]},
                                 "board/main": {"headline": "オンラインで開くと決まりました"}, "waits/w01": None, "unknowns/ask-role": None}, log=["オンラインに決まった"])
        self.assertEqual(code, 0, out)
        c.write(out)
        self.assertEqual((c["todos/t01"]["status"], c["decisions/d01"]["status"], c["todos/t03"]["status"]), ("done", "done", "open"))
        self.assertEqual((c["decisions/d01"]["note"], c["todos/t01"]["threadId"]), ("録画する", "T1"))
        self.assertEqual((c["todos/t03"]["asks"], c["todos/t09"]["done"], c["todos/t09"]["status"]), ([], False, "open"))
        self.assertEqual(c["log/main"]["items"][-1], {"at": "1/12", "text": "オンラインに決まった"})
        self.assertEqual(len(c["log/main"]["items"]), len(SAMPLE["log/main"]["items"]) + 1)
        self.assertNotIn("unknowns/ask-role", c.docs)
        self.assertIn("まだ反映していない0件", c.pull()[1])

    def test_記録には理由も書ける(self):
        c = self.c
        c.pull()
        code, out = c.patch(log=["電話した", {"text": "オンラインにした", "why": "日程を動かせないため"}])
        self.assertEqual(code, 0, out)
        c.write(out)
        self.assertEqual(c["log/main"]["items"][-2:], [{"at": "1/12", "text": "電話した"}, {"at": "1/12", "text": "オンラインにした", "why": "日程を動かせないため"}])
        for bad in ({"why": "x"}, {"text": "x", "at": "1/1"}, 3, ""):
            c.pull()
            with self.assertRaisesRegex(sync.Stop, "log は、文字か"):
                c.patch(log=[bad])

    def test_返答を書けば_返答ありになる(self):
        self.c.press("1", "todos/t01", "ask", "【質問】")
        self.c.pull()
        code, out = self.c.patch(set={"todos/t01": {"reply": "窓口は15時までです。"}})
        self.c.write(out)
        self.assertEqual(self.c["todos/t01"]["status"], "waiting")

    def test_不明への返事と仮の答えを反映する(self):
        c = self.c
        c.press("1", "unknowns/u01", "assume", "【仮で進める】", assumed=True)
        c.press("2", "unknowns/ask-role", "found", "【不明への返事】課長の承認が要る")
        code, out = c.pull()
        self.assertIn("仮で進行中：録画はしない", out)
        self.assertIn("見直す所（不明への返事）", out)
        self.assertIn("resolved、まだなら next か reply", c.patch()[1])
        code, out = c.patch(set={"unknowns/ask-role": {"resolved": True}, "unknowns/u01": {"reply": "案内を録画なしで直しました。"}}, log=["録画なしで進める"])
        self.assertEqual(code, 0, out)
        c.write(out)
        self.assertEqual((c["unknowns/ask-role"]["resolved"], c["unknowns/ask-role"]["status"]), (True, "done"))
        self.assertEqual((c["unknowns/u01"]["resolved"], c["unknowns/u01"]["assumed"], c["unknowns/u01"]["status"]), (False, True, "waiting"))
        self.assertIn("まだ反映していない0件", c.pull()[1])

    def test_聞く文面を頼まれたら_不明の行で返す(self):
        self.c.press("1", "unknowns/ask-role", "request", "【依頼】聞く文面")
        self.c.pull()
        code, out = self.c.patch(set={"unknowns/ask-role": {"copies": [{"k": "聞く文面", "v": "承認は要りますか。"}], "reply": "文面を作りました。"}})
        self.assertEqual(code, 0, out)

    def test_見立てのまま作ったら_仮の答えになる(self):
        (self.dir / "intake.json").write_text(json.dumps({"goal": {"guess": "講座を開く"}, "go": True}), encoding="utf-8")
        code, out = quiet(sync.start, self.dir / "in.json", self.dir / "intake.json", self.dir / "out", TODAY, False)
        self.assertEqual(code, 0, out)
        made = json.loads((self.dir / "out" / "board.json").read_text(encoding="utf-8"))
        self.assertEqual((made["unknowns/ask-goal"]["assume"], made["unknowns/ask-goal"]["assumed"]), ("講座を開く", True))
        self.assertNotIn("assume", made["unknowns/ask-now"])

    def test_返事が来たら_次のやることを足すよう促す(self):
        c = self.c
        c.press("1", "waits/w01", "answer", "【返事が来た】取れた", done=True)
        c.press("2", "waits/w01", "reopen", "【返事待ちに戻した】", done=False)
        c.press("3", "waits/w01", "answer", "【返事が来た】やはり取れた", done=True)
        out = c.pull()[1]
        self.assertEqual(out.count("（あとで押し直し）"), 2)
        self.assertIn("見直す所（返事が来た）：返事の中身で決まった次のやること", out)
        out = c.patch()[1]
        for t in ("やることも判断も足していない", "次に何をするかの reply がない"):
            self.assertIn(t, out)
        code, out = c.patch(set={"waits/w01": {"reply": "次は案内を仕上げます。"}, "todos/t09": {"order": 9, "title": "案内を仕上げる", "kind": "作業", "due": "2027-01-15", "how": ["直す"]}, "board/main": {"headline": "会場が取れました"}}, log=["会場が取れた"])
        self.assertEqual(code, 0, out)
        self.assertNotIn("reply がない", out)
        c.write(out)
        self.assertEqual((c["waits/w01"]["status"], c["waits/w01"]["done"], c["inbox/3"]["state"]), ("waiting", True, "done"))

    def test_前の版の待っている返事は_次に直すときに移る(self):
        c = self.c
        del c.docs["waits/w01"]
        c["board/main"]["waits"] = [{"who": "会場", "what": "可否", "due": "2027-01-14"}, {"who": "講師", "what": "録画の許可"}]
        self.assertIn("待ち waits/w02｜講師", c.pull()[1])
        code, out = c.patch(set={"waits/w01": None, "waits/w02": {"next": "録画の準備をする"}})
        self.assertEqual(code, 0, out)
        c.write(out)
        self.assertNotIn("waits", c["board/main"])
        self.assertNotIn("waits/w01", c.docs)
        self.assertEqual(c["waits/w02"], {"order": 2, "done": False, "status": "open", "who": "講師", "what": "録画の許可", "next": "録画の準備をする"})
        c.pull()
        self.assertIn("変わる所はない", c.patch()[1])

    def old(self):
        """0.3.0までのスキルで作ったボードにする"""
        c = self.c
        del c.docs["waits/w01"], c.docs["prefs/page"]
        c["board/main"]["waits"] = [{"who": "会場", "what": "可否", "due": "2027-01-14"}, {"who": "講師", "what": "録画の許可"}]
        return c

    def test_画面が新しければ_入れ替えを勧めない(self):
        out = self.c.pull()[1]
        self.assertNotIn("画面が古い", out)
        self.assertNotIn("スキルが古い", out)
        self.c["prefs/page"]["version"] = "0.0.1"  # 版が前でも、画面の中身が同じなら勧めない
        self.assertNotIn("画面が古い", self.c.pull()[1])

    def test_画面が古ければ_先に入れ替えを勧める(self):
        c = self.c
        c["prefs/page"].update(version="0.0.1", id="x")
        out = c.pull()[1]
        self.assertTrue(out.startswith("## 画面が古い\nボードの画面は0.0.1"), out)
        self.assertIn("先に、画面の入れ替えを本人に勧める", out)
        del c.docs["prefs/page"]
        out = c.pull()[1]
        self.assertTrue(out.startswith("## 画面が古い\n画面の版の記録がない"), out)
        self.assertIn("待っている返事が画面に出ていない", out)

    def test_画面のほうが新しければ_スキルを新しくするよう勧める(self):
        self.c["prefs/page"].update(version="999.0.0", id="x")
        out = self.c.pull()[1]
        self.assertIn("スキルが古い", out)
        self.assertNotIn("画面が古い", out)
        with self.assertRaises(sync.Stop):
            sync.page(self.dir)

    def test_古い画面のうちは_待っている返事を前の形のまま書く(self):
        c = self.old()
        waits = copy.deepcopy(c["board/main"]["waits"])
        self.assertIn("0.3.0までの画面", c.pull()[1])
        code, out = c.patch(set={"board/main": {"headline": "準備を進めています"}})
        self.assertEqual(code, 0, out)
        c.write(out)
        self.assertEqual((c["board/main"]["waits"], c["board/main"]["headline"]), (waits, "準備を進めています"))
        c.pull()
        code, out = c.patch(set={"waits/w01": {"done": True, "reply": "取れました"}, "waits/w02": {"due": "2027-01-22"}, "waits/w03": {"order": 3, "who": "印刷会社", "what": "見積", "next": "頼む"}})
        self.assertEqual(code, 0, out)
        self.assertIn("待ちへの reply は残らない", out)
        c.write(out)
        self.assertEqual(c["board/main"]["waits"], [{"who": "講師", "what": "録画の許可", "due": "2027-01-22"}, {"who": "印刷会社", "what": "見積", "next": "頼む"}])
        c.pull()
        code, out = c.patch(set={"waits/w01": None, "waits/w02": None})
        c.write(out)
        self.assertEqual(c["board/main"]["waits"], [])
        self.assertFalse([p for p in c.docs if p.startswith("waits/")])

    def test_画面を入れ替えると_勧めなくなり待っている返事が移る(self):
        c = self.old()
        c.pull()
        code, out = quiet(sync.page, self.dir)
        self.assertEqual(code, 0, out)
        self.assertIn("<title>公開講座の開催準備｜すぐやる</title>", (self.dir / "page" / "index.html").read_text(encoding="utf-8"))
        c.write(out)
        self.assertNotIn("画面が古い", c.pull()[1])
        code, out = c.patch()
        self.assertEqual(code, 0, out)
        c.write(out)
        self.assertNotIn("waits", c["board/main"])
        self.assertEqual((c["waits/w01"]["who"], c["waits/w02"]["who"]), ("会場", "講師"))
        c["prefs/page"].update(version="0.0.1", id="x")  # 次の版で、もう一度入れ替える
        c.pull()
        c.write(quiet(sync.page, self.dir)[1])
        self.assertEqual(c["prefs/page"], sync.screen())

    def test_添付の番号と渡せなかったものを並べる(self):
        self.c.press("1", "todos/t01", "ask", "【質問・報告】\n添付：資料.zip", files=[{"name": "資料.zip", "items": [{"id": "abc123", "name": "資料.zip の中身.txt", "type": "text/plain"}], "skip": ["表.xlsx（渡せない形式）"]}])
        out = self.c.pull()[1]
        for t in ("添付｜資料.zip の中身.txt｜text/plain｜abc123", "渡せなかったもの｜表.xlsx", "read_asset"):
            self.assertIn(t, out)

    def test_書き忘れを知らせる(self):
        self.c.press("1", "todos/t01", "done", "【できた】", done=True)
        self.c.press("2", "todos/t02", "ask", "【質問】")
        self.c.pull()
        code, out = self.c.patch()
        for t in ("のままでよいか", "作業記録（log）が空", "todos/t02: 聞かれたこと"):
            self.assertIn(t, out)
        self.assertIn("反映していない内容が2件残る", self.c.patch(seen=[])[1])

    def test_操作とぶつかったらやり直せる(self):
        c = self.c
        c.press("1", "decisions/d01", "decide", "【判断】", choice="online", status="open")
        c.pull()
        code, out = c.patch(set={"board/main": {"headline": "決まりました"}}, log=["決まった"])
        c.press("2", "decisions/d01", "decide", "【判断】", choice="delay")
        with self.assertRaises(RuntimeError):
            c.write(out)
        code, out = c.pull(retry=True)
        self.assertIn("前に読んだあと変わった所：decisions/d01", out)
        self.assertIn("あとから届いた内容（反映したら patch.json の seen に足す）：2", out)
        code, out = c.patch(seen=["1", "2"])
        c.write(out)
        self.assertEqual((c["decisions/d01"]["choice"], c["decisions/d01"]["status"]), ("delay", "done"))
        self.assertEqual(c["board/main"]["headline"], "決まりました")

    def test_間違った直しは書き込みにならない(self):
        self.c.pull()
        code, out = self.c.patch(set={"todos/t01": {"warn": "1/14（火）まで"}})
        self.assertEqual(code, 1)
        self.assertNotIn("db_write_files", out)
        for bad in ({"inbox/1": {"state": "done"}}, {"todos/t01": {"threadId": "x"}}, {"log/main": {"items": []}}, {"board/main": None}):
            with self.assertRaises(sync.Stop):
                self.c.patch(set=bad)

    def test_読み忘れた集まりがあれば止まる(self):
        with self.assertRaises(sync.Stop):
            sync.docs(["board=-"])


class Command(unittest.TestCase):
    """入り口。並び順が違っても動き、終了コードで進めるかが分かる"""

    def run_(self, *a):
        old, sys.argv = sys.argv, ["board.py", *map(str, a)]
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                return board.main()
        except SystemExit as e:
            return e.code
        finally:
            sys.argv = old

    def test_通しで動く(self):
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), "utf-8")):
            t = pathlib.Path(t)
            self.assertEqual(self.run_("intake", t / "intake.json"), 0)
            self.assertEqual(self.run_("days", "2027-02-26", "-3"), 0)
            self.assertEqual(self.run_("days", "2027-02-30"), 2)
            self.assertEqual(self.run_("sample", t / "b.json", "--today", "2027-01-12"), 0)
            self.assertEqual(self.run_("start", t / "b.json", t / "out"), 1)
            self.assertEqual(self.run_("start", t / "b.json", t / "out", "--sample", "--today", "2027-01-12"), 0)
            data = json.loads((t / "out" / "board.json").read_text(encoding="utf-8"))
            pairs = []
            for c in sync.COLL:
                rows = [json.dumps({"id": p.split("/")[1], "data": d, "version": 1}) for p, d in data.items() if p.startswith(c + "/")]
                (t / f"{c}.txt").write_text("\n".join(rows), encoding="utf-8")
                pairs.append(f"{c}={c + '.txt' if rows else '-'}")
            self.assertEqual(self.run_("pull", t, "--from", t, *pairs, "--same", t / "out" / "board.json", "--today", "2027-01-12"), 0)
            self.assertEqual(self.run_("apply", t, "--today", "2027-01-12"), 0)
            self.assertEqual(self.run_("preview", t / "state.json", t / "p.html", "--today", "2027-01-12"), 0)


class Sample(unittest.TestCase):
    def test_どの日に作っても見本に直す所はない(self):
        for n in range(0, 800, 7):
            t = TODAY + datetime.timedelta(days=n)
            err, warn = rules.check(board.sample(t), t)
            self.assertEqual(err, [], t)
            self.assertTrue(all("祝日" in w for w in warn), (t, warn))


class Version(unittest.TestCase):
    def test_番号と変更履歴がそろっている(self):
        v = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(v, r"^\d+\.\d+\.\d+$")
        heads = re.findall(r"^## (.+)$", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
        self.assertEqual([h for h in heads if h != "未リリース"][0], v)


if __name__ == "__main__":
    unittest.main()
