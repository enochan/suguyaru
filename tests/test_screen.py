"""画面の試験。ChromeかEdgeでボードを開き、押した結果を見る。どちらもなければ飛ばす（場所は環境変数CHROMEでも渡せる）"""
import concurrent.futures, copy, html, json, os, pathlib, re, shutil, subprocess, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True
import board

SAMPLE = json.loads((ROOT / "references" / "sample-board.json").read_text(encoding="utf-8"))
PLACES = [os.environ.get("CHROME"), *map(shutil.which, ("google-chrome", "chromium", "chrome", "msedge")),
          "C:/Program Files/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
          "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
CHROME = next((p for p in PLACES if p and pathlib.Path(p).exists()), None)

TOOLS = """const W=ms=>new Promise(r=>setTimeout(r,ms)),B=(row,t)=>[...row.querySelectorAll('button')].find(b=>b.textContent===t),
R=t=>[...document.querySelectorAll('li.row')].find(l=>l.textContent.includes(t)),G=k=>previewStore[k],TY=(i,v)=>{i.value=v;i.dispatchEvent(new Event('input'))},
$i=i=>document.getElementById(i),TAG=r=>r.querySelector('small').textContent,OPEN=r=>{r.querySelector('details').open=true;return r},
STEP=r=>r.querySelector('.steps')?.textContent||'',
IN=()=>Object.entries(previewStore).filter(x=>x[0].startsWith('inbox/')).map(x=>x[1]),
DONE=async()=>{const db=await claude.use('db');for(const k of Object.keys(previewStore))if(k.startsWith('inbox/'))await db.doc(k).update({state:'done'});return db};"""


def link(body):
    return "{canSendToClaude:async()=>'available',anchorFor:async()=>({}),sendToClaude:async a=>{" + body + "}}"


OK = link("SENT.push(a.text);return{threadId:'t'}")
SLOW = link("await W(400);SENT.push(a.text);return{threadId:'t'}")
FAIL = "throw{code:'%s'}"
STILL = """const r=OPEN(R('%s'));%sawait W(200);
const f=()=>r.querySelector('.did')||[...r.querySelectorAll('.btns button')].find(b=>/できた|決める/.test(b.textContent));
const snap=()=>{const b=f().getBoundingClientRect();return JSON.stringify([b.x,Math.round(b.y+b.height/2),Math.round(r.getBoundingClientRect().height),Math.round(r.querySelector('textarea').getBoundingClientRect().y),[...document.querySelectorAll('li.row details[open]')].length])};
const seen=new Set([snap()]);f().click();for(let i=0;i<60;i++){await W(25);seen.add(snap())}return{動いた回数:seen.size-1,札:TAG(r)}"""


def edit(path, **k):
    d = copy.deepcopy(SAMPLE)
    d[path] = {**d.get(path, {}), **k}
    return d


GUIDE = "(setTimeout(()=>window.G0=document.getElementById('guide').open,700)," + OK + ")"
# 名前: (動かすこと, つながりのまね, 期待する結果, データ)
CASES = {
    "できたを押すと届き、記録に残る": ("const r=R('会場に電話');TY($i('q-t01'),'15日までに返事');B(r,'できた').click();await W(1500);return{done:G('todos/t01').done,n:SENT.length,本文:SENT[0].includes('15日までに返事'),state:IN().map(x=>x.state),欄:$i('q-t01').value}",
                        OK, {"done": True, "n": 1, "本文": True, "state": ["sent"], "欄": ""}, None),
    "許可がなければ残り、送り直せる": ("const r=OPEN(R('申込フォームを作る'));B(r,'できた').click();await W(800);const a=IN()[0].state;CM.sendToClaude=async x=>{SENT.push(x.text);return{threadId:'t'}};B(r,'もう一度送る').click();await W(800);return{a,n:SENT.length,後:IN()[0].state}",
                       link(FAIL % "consent_required"), {"a": "saved", "n": 1, "後": "sent"}, None),
    "届かなかった分は次と一緒に届く": ("const r=R('会場に電話');for(const t of ['一つ目','二つ目']){TY($i('q-t01'),t);B(r,'送る').click();await W(500)}const a=IN().map(x=>x.state);CM.sendToClaude=async x=>{SENT.push(x.text);return{threadId:'t'}};TY($i('q-t01'),'三つ目');B(r,'送る').click();await W(500);return{a,全部:['一つ目','二つ目','三つ目'].every(t=>SENT[0].includes(t)),後:IN().map(x=>x.state)}",
                       link(FAIL % "claude_unavailable"), {"a": ["saved", "saved"], "全部": True, "後": ["sent"] * 3}, None),
    "送信中に書き足した文は消えない": ("const r=R('会場に電話'),q=$i('q-t01');TY(q,'質問1');B(r,'送る').click();await W(500);TY(q,'追記');await W(3500);return{欄:q.value,控え:G('drafts/q-t01').v}",
                       link("await W(2000);SENT.push(a.text);return{threadId:'t'}"), {"欄": "追記", "控え": "追記"}, None),
    "返事が来なくても、保存はされる": ("const r=R('会場に電話');TY($i('q-t01'),'質問');B(r,'送る').click();await W(500);return IN().map(x=>x.state)", link("return new Promise(()=>{})"), ["saved"], None),
    "依頼ボタンは続けて押しても1回": ("const f=()=>B(R('講師に'),'Gmailに下書き').click();f();f();await W(500);f();await W(500);return{n:SENT.length,押せない:B(R('講師に'),'Gmailに下書き').disabled}", OK, {"n": 1, "押せない": True}, None),
    "返答は確認するまで上に残る": ("const r=OPEN(R('企画書の承認')),a=!r.closest('#past');B(r,'確認しました').click();await W(300);return{a,後:!!r.closest('#past')}", OK, {"a": True, "後": True}, edit("todos/t04", reply="1つ抜けています", status="waiting")),
    "別の画面の書きかけを取り込む": ("const q=$i('q-t01');TY(q,'この画面の文');await W(1500);const db=await claude.use('db');await db.doc('drafts/q-t02').set({v:'別画面の文',at:Date.now()+5000});await W(100);return[q.value,$i('q-t02').value]", OK, ["この画面の文", "別画面の文"], None),
    "古い選びかけより、決めた内容を優先する": ("OPEN(R('会場が取れなかったら'));$i('c-d01-delay').click();await W(1400);const db=await claude.use('db');await db.doc('decisions/d01').update({choice:'online',status:'done',decidedAt:new Date(Date.now()+60000).toISOString()});await W(200);return document.querySelector('[name=c-d01]:checked').id", OK, "c-d01-online", None),
    "判断を決めて反映されるまで": ("const r=OPEN(R('会場が取れなかったら'));$i('c-d01-online').click();TY($i('n-d01'),'録画は確認');B(r,'これで決める').click();await W(800);const d=G('decisions/d01'),a=STEP(r).includes('届いた')&&STEP(r).includes('反映待ち');const db=await DONE();await db.doc('decisions/d01').update({status:'done'});await W(100);return{choice:d.choice,note:d.note,届いた:SENT[0].includes('オンラインに切り替える'),a,後:TAG(r).includes('決定')}",
                    OK, {"choice": "online", "note": "録画は確認", "届いた": True, "a": True, "後": True}, None),
    "描き直しても入力の位置を守る": ("OPEN(R('申込フォームを作る'));const q=$i('q-t02');q.focus();TY(q,'あいうえお');q.setSelectionRange(2,2);const db=await claude.use('db');await db.doc('todos/t02').update({reply:'返答',status:'waiting'});await W(200);const a=document.activeElement;return[a.id,a.selectionStart,a.value]", OK, ["q-t02", 2, "あいうえお"], None),
    "できたの後は、進み具合が押した場所に出る": ("const r=R('会場に電話'),o=[];B(r,'できた').click();await W(200);o.push(STEP(r));await W(700);o.push(STEP(r));const db=await DONE();await W(100);o.push(STEP(r));return{o,印:r.querySelector('.did').textContent,戻すボタンはない:!B(r,'未完了に戻す')}",
                        SLOW, {"o": ["✓ 保存… Claudeに送信中○ 反映", "✓ 保存✓ Claudeに届いた… 反映待ち", "✓ 保存✓ Claudeに届いた✓ 反映した"], "印": "✓できた", "戻すボタンはない": True}, None),
    "届かないと、押した場所に理由と送り直しが出る": ("const r=R('会場に電話');B(r,'できた').click();await W(500);const a=STEP(r),理由=r.textContent.includes('許可して');CM.sendToClaude=async x=>{await W(400);SENT.push(x.text);return{threadId:'t'}};B(r,'もう一度送る').click();await W(100);const b=STEP(r);await W(700);return{a,理由,b,後:STEP(r),n:SENT.length,残った文:r.textContent.includes('許可して')}",
                        link(FAIL % "consent_required"), {"a": "✓ 保存! まだ届いていません○ 反映", "理由": True, "b": "✓ 保存… Claudeに送信中○ 反映", "後": "✓ 保存✓ Claudeに届いた… 反映待ち", "n": 1, "残った文": False}, None),
    "押す前から3つの段階が見え、保存できなければ戻る": ("const r=R('会場に電話'),a=STEP(r),db=await claude.use('db'),doc=db.doc;db.doc=p=>p.startsWith('inbox/')?{set:async()=>{throw 0}}:doc(p);B(r,'できた').click();await W(300);return{a,後:STEP(r),文:r.textContent.includes('保存できませんでした'),片付いた行:STEP(R('企画書の承認'))}",
                        OK, {"a": "○ 保存○ Claudeに届く○ 反映", "後": "○ 保存○ Claudeに届く○ 反映", "文": True, "片付いた行": ""}, None),
    "取り消すと、押す前に戻る": ("const r=R('会場に電話');B(r,'できた').click();await W(500);B(r,'取り消す').click();await W(500);return{done:G('todos/t01').done,種類:IN().map(x=>x.kind),ボタン:!!B(r,'できた'),段階:STEP(r),文:r.textContent.includes('未完了に戻し、Claudeに届きました。')}",
                        OK, {"done": False, "種類": ["done", "reopen"], "ボタン": True, "段階": "○ 保存○ Claudeに届く○ 反映", "文": True}, None),
    "次のやることへ進める": ("const r=R('会場に電話');B(r,'できた').click();await W(500);B(r,'次のやることへ ↓').click();await W(100);return R('会場が取れなかったら').querySelector('details').open", OK, True, None),
    "できたの後に質問しても、進み具合は混ざらない": ("const r=R('会場に電話');B(r,'できた').click();await W(500);TY($i('q-t01'),'質問');B(r,'送る').click();await W(500);return{段階:STEP(r),文:r.textContent.includes('返答を待っています')}", OK, {"段階": "✓ 保存✓ Claudeに届いた… 反映待ち", "文": True}, None),
    "同じ内容では決め直さない": ("const r=OPEN(R('会場が取れなかったら'));$i('c-d01-online').click();B(r,'これで決める').click();await W(500);B(r,'決め直す').click();await W(500);const a=SENT.length;$i('c-d01-delay').click();B(r,'決め直す').click();await W(500);return{a,後:SENT.length,choice:G('decisions/d01').choice}", OK, {"a": 1, "後": 2, "choice": "delay"}, None),
    "できたを押しても画面が動かない": (STILL % ("会場に電話", ""), SLOW, {"動いた回数": 0}, None),
    "決めても画面が動かない": (STILL % ("会場が取れなかったら", "r.querySelector('input[type=radio]').click();"), SLOW, {"動いた回数": 0}, None),
    "終えた行は、画面を離れてから移る": ("const r=R('会場に電話');B(r,'できた').click();await W(900);await DONE();await W(100);const a=!!r.closest('#todos');Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'));await W(300);return{a,後:!!r.closest('#past')}", OK, {"a": True, "後": True}, None),
    "引き継ぎの資料": ("let g;DL.save=async x=>{g=x;return{status:'saved'}};$i('hand').click();await W(200);return{md:/\\.md$/.test(g.filename),節:['いまの状況','概要','これからやること','待っている返事','まだ分からないこと','段取り','終わったこと'].filter(t=>!g.data.includes('## '+t)),リンク:g.data.includes('[企画書](https://example.com/plan)')}", OK, {"md": True, "節": [], "リンク": True}, None),
    "届かない理由で文が変わる": ("const o=[];for(const s of ['no_session','writers_only','off','available']){CM.canSendToClaude=async()=>s;document.dispatchEvent(new Event('visibilitychange'));await W(100);o.push($i('off').hidden?'':$i('off').textContent)}return{違う:new Set(o).size,つながれば消える:o[3]==='',記録:G('prefs/link').state}", OK, {"違う": 4, "つながれば消える": True, "記録": "available"}, None),
    "使い方は初めて開いたときに出る": ("await W(300);return{出た:G0,閉じた:!$i('guide').open,記録:G('prefs/main').guideSeen}", GUIDE, {"出た": True, "閉じた": True, "記録": True}, None),
    "使い方は2回目からは出ない": ("return G0", GUIDE, False, edit("prefs/main", guideSeen=True)),
    "リンクは名前だけの箇条書き": ("return[...document.querySelectorAll('#about .lk')].map(u=>[...u.children].map(l=>l.textContent))", OK, [["#公開講座-準備", "#会場-予約"], ["企画書"]], None),
    "文字が極太にならない": ("return[...document.body.querySelectorAll('*')].filter(e=>getComputedStyle(e).fontWeight>700).map(e=>e.className||e.tagName)", OK, [], None),
    "P0からP2の振り分けがコードと同じ": ("return[...document.querySelectorAll('#todos .p')].map(g=>[...g.querySelectorAll('li.row')].length)", OK, "level", None),
}


def run(js, cm, data, folder):
    page = folder / "t.html"
    board.preview(data or SAMPLE, page, "2027-01-12")
    t = page.read_text(encoding="utf-8")
    for a, b in (("n==='db'?db:null", "n==='db'?db:n==='downloads'?window.DL:window.CM"), ("const PREVIEW='previewStore' in window;", "const PREVIEW=false;")):
        assert t.count(a) == 1, "画面のコードが変わり、試験のつなぎ方が合わない：" + a
        t = t.replace(a, b)
    i = t.index("<script>")
    t = t[:i] + "<script>window.SENT=[];window.DL={};" + TOOLS + "window.CM=" + cm + "</script>" + t[i:]
    t = t.replace("</body>", "<script>setTimeout(async()=>{let o;try{$i('start').click();o=await(async()=>{" + js + "})()}catch(e){o='止まった：'+e}const p=document.createElement('pre');p.id='OUT';p.textContent=JSON.stringify(o);document.body.append(p)},800)</script></body>")
    page.write_text(t, encoding="utf-8")
    out = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={folder / 'u'}", "--virtual-time-budget=15000", "--dump-dom", page.as_uri()], capture_output=True, timeout=90).stdout.decode("utf-8", "replace")
    m = re.search(r'<pre id="OUT">(.*?)</pre>', out, re.S)
    return json.loads(html.unescape(m[1])) if m else "結果が出ない"


@unittest.skipUnless(CHROME, "ChromeもEdgeもない")
class Screen(unittest.TestCase):
    def test_画面(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t, concurrent.futures.ThreadPoolExecutor(min(10, max(2, (os.cpu_count() or 4) // 2))) as pool:
            jobs = {}
            for i, (name, (js, cm, _, data)) in enumerate(CASES.items()):
                d = pathlib.Path(t).resolve() / str(i)
                d.mkdir()
                jobs[name] = pool.submit(run, js, cm, data, d)
            for name, (_, _, want, _) in CASES.items():
                with self.subTest(name):
                    got = jobs[name].result()
                    if want == "level":
                        import datetime, rules
                        lv = [rules.level(d, datetime.date(2027, 1, 12)) for p, d in SAMPLE.items() if p.startswith(("todos/", "decisions/")) and not rules.finished(p, d)]
                        want = [lv.count(i) for i in range(3)]
                    if isinstance(want, dict) and isinstance(got, dict):
                        got = {k: got.get(k) for k in want}
                    self.assertEqual(got, want)


if __name__ == "__main__":
    unittest.main()
