"""画面の試験。ChromeかEdgeでボードを開き、押した結果を見る。どちらもなければ飛ばす（場所は環境変数CHROMEでも渡せる）"""
import base64, concurrent.futures, contextlib, copy, datetime, html, http.server, io, json, os, pathlib, re, shutil, subprocess, sys, tempfile, threading, unittest, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True
import board, days, rules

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
DONE=async()=>{const db=await claude.use('db');for(const k of Object.keys(previewStore))if(k.startsWith('inbox/'))await db.doc(k).update({state:'done'});return db},
UP=[],AS={upload:async(b,o)=>{const id='x'+UP.length;UP.push({id,type:o.type,text:await b.text()});return{id}},delete:async id=>{UP.push({消した:id})}},
F=(n,b64,type='')=>new File([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],n,{type}),
PASTE=(q,files,text)=>{const d=new DataTransfer();files.forEach(f=>d.items.add(f));if(text)d.setData('text/plain',text);const e=new ClipboardEvent('paste',{clipboardData:d,cancelable:true,bubbles:true});q.dispatchEvent(e);return e.defaultPrevented},
ATT=i=>$i('a-'+i).textContent,
LOAD=async i=>{for(let n=0;n<400&&ATT(i).includes('読み込み中');n++)await W(25)},FILES=()=>IN().at(-1).files;"""


def b64(b):
    return base64.b64encode(b).decode()


def packed(files):
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in files.items():
            z.writestr(n, b)
    return f.getvalue()


NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
PNG = b"\x89PNG\r\n\x1a\n"
P = "<w:p>%s<w:r><w:t>%s</w:t></w:r></w:p>"
DOCX = packed({
    "word/styles.xml": f'<w:styles {NS}><w:style w:styleId="1"><w:name w:val="heading 1"/></w:style></w:styles>',
    "word/document.xml": f"<w:document {NS}><w:body>" + P % ('<w:pPr><w:pStyle w:val="1"/></w:pPr>', "見積の件") + P % ("<w:pPr><w:numPr/></w:pPr>", "700部")
    + "<w:p><w:r><w:t>残る</w:t></w:r><w:del><w:r><w:delText>消えた</w:delText></w:r></w:del></w:p>"
    + "<w:tbl><w:tr><w:tc>" + P % ("", "品名") + "</w:tc><w:tc>" + P % ("", "数") + "</w:tc></w:tr></w:tbl></w:body></w:document>",
    "word/comments.xml": f"<w:comments {NS}><w:comment>" + P % ("", "要確認") + "</w:comment></w:comments>",
    "word/media/image1.png": PNG})
ZIP = packed({"資料/メモ.txt": "会場は3階".encode("shift_jis"), "a.md": "# 手順", "図.png": PNG, "表.xlsx": b"PK\0\0", "録画.MP4": b"\0\0", "__MACOSX/._a.md": b"\0", "申込.docx": DOCX})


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


# 見本の今日（1/12の9時）と、4日前に開いた時刻。端末の時刻で数える
NOW, VISIT = (int(datetime.datetime(2027, 1, d, 9).timestamp() * 1000) for d in (12, 8))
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
    "送るは最初から見え、書くと押せる": ("const r=OPEN(R('会場に電話')),q=$i('q-t01'),b=B(r,'送る'),o=[b.offsetWidth>0&&b.disabled];for(const v of ['あ','','質問']){TY(q,v);o.push(b.disabled)}b.click();await W(500);return[...o,B(r,'送る').disabled,SENT.length]", OK, [True, False, True, False, True, 1], None),
    "付けられる種類は、乗せる・移る・押すと出て、読み上げにも伝わる": ("OPEN(R('会場に電話'));const k=$i('k-a-todos-t01'),b=k.previousSibling,x=k.parentNode,o=[],s=()=>o.push(!k.hidden),e=(n,pointerType='mouse')=>x.dispatchEvent(new PointerEvent(n,{pointerType}));s();e('pointerenter');s();e('pointerleave');s();b.focus();s();dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}));s();b.click();e('pointerleave','touch');s();document.body.dispatchEvent(new Event('pointerdown',{bubbles:true}));s();return{o,名前:b.getAttribute('aria-label'),説明:[b,B(R('会場に電話'),'ファイルを付ける')].every(n=>$i(n.getAttribute('aria-describedby'))===k),役割:k.getAttribute('role'),zip:k.textContent.includes('zip')}",
                            OK, {"o": [False, True, False, True, False, True, False], "名前": "付けられるファイルの種類", "説明": True, "役割": "tooltip", "zip": True}, None),
    "ファイルを貼り付けて、質問と一緒に送れる": (f"const r=OPEN(R('会場に電話')),q=$i('q-t01');const 止めた=PASTE(q,[F('メモ.txt','{b64('会場は3階'.encode('shift_jis'))}')],'メモ.txt');await LOAD('todos-t01');const 欄=ATT('todos-t01');B(r,'送る').click();await W(600);return{{止めた,欄,本文:SENT[0].includes('添付：メモ.txt'),置いた:UP,files:FILES(),後:ATT('todos-t01'),控え:G('drafts/a-todos-t01')?.v?.length??0}}",
                            OK, {"止めた": True, "欄": "メモ.txt外す", "本文": True, "置いた": [{"id": "x0", "type": "text/plain", "text": "会場は3階"}], "files": [{"name": "メモ.txt", "items": [{"id": "x0", "name": "メモ.txt", "type": "text/plain"}]}], "後": "", "控え": 0}, None),
    "Wordは見出しと表を残した文字になる": (f"PASTE($i('q-t01'),[F('見積.docx','{b64(DOCX)}')]);await LOAD('todos-t01');return UP.map(x=>[x.type,x.type==='image/png'?'':x.text])",
                            OK, [["text/markdown", "# 見積の件\n\n- 700部\n\n残る\n\n| 品名 | 数 |\n| --- | --- |\n\n## コメント\n\n- 要確認\n"], ["image/png", ""]], None),
    "zipは中身をまとめて渡し、渡せないものを知らせる": (f"PASTE($i('q-t01'),[F('資料.zip','{b64(ZIP)}')]);await LOAD('todos-t01');const a=draftOf('a-todos-t01')[0];return{{名前:a.items.map(x=>x.name),件数:a.count,skip:a.skip,中:['===== 資料/メモ.txt =====\\n会場は3階','# 手順','# 見積の件'].every(t=>UP[0].text.includes(t)),欄:ATT('todos-t01').includes('渡せなかったもの：表.xlsx')}}".replace("draftOf('a-todos-t01')", "JSON.parse(Object.entries(localStorage).find(x=>x[0].endsWith('#a-todos-t01'))[1]).v"),
                            OK, {"名前": ["資料.zip の中身.txt", "資料.zip/図.png", "資料.zip/申込.docx/word/media/image1.png"], "件数": 5, "skip": ["表.xlsx（渡せない形式）", "録画.MP4（動画は付けられません。）"], "中": True, "欄": True}, None),
    "文章の貼り付けは、いつもどおり": (f"const f=[F('image.png','{b64(PNG)}','image/png')];const a=PASTE($i('q-t01'),f,'コピーした文章'),b=PASTE($i('q-t01'),f);await LOAD('todos-t01');return[a,b,UP.length]", OK, [False, True, 1], None),
    "読めないファイルは理由を出し、外すと消える": (f"const r=OPEN(R('会場に電話')),q=$i('q-t01');PASTE(q,[F('表.xlsx','UEsDBAAA'),F('壊れた.zip','AAAA'),F('a.txt','YQ==')]);await LOAD('todos-t01');const a=ATT('todos-t01');B(r,'外す').click();await W(100);return{{理由:a.includes('PDFかCSV')&&a.includes('zipとして開けません'),消した:UP.at(-1),送れない:B(r,'送る').disabled}}",
                            OK, {"理由": True, "消した": {"消した": "x0"}, "送れない": True}, None),
    "動画は付けられない": ("PASTE($i('q-t01'),[F('a.mp4','AAAA','video/mp4'),F('b.MOV','AAAA','video/quicktime'),F('録画','AAAA','video/webm'),F('c.ts','YQ==','video/mp2t')]);await LOAD('todos-t01');return{断った:ATT('todos-t01').split('動画は付けられません').length-1,置いた:UP.map(x=>x.text),一覧:$i('k-a-todos-t01').textContent.includes('動画')}",
                            OK, {"断った": 3, "置いた": ["a"], "一覧": False}, None),
    "判断とできたにも付けられる": ("const d=OPEN(R('会場が取れなかったら'));$i('c-d01-online').click();PASTE($i('n-d01'),[F('a.txt','YQ==')]);await LOAD('decisions-d01');B(d,'これで決める').click();await W(600);const a=FILES()[0].name,r=R('会場に電話');PASTE($i('q-t01'),[F('b.txt','Yg==')]);await LOAD('todos-t01');B(r,'できた').click();await W(600);return[a,FILES()[0].name,IN().at(-1).kind]", OK, ["a.txt", "b.txt", "done"], None),
    "読み込み中は送らずに待つ": ("const r=OPEN(R('会場に電話')),up=AS.upload;AS.upload=async(...a)=>{await W(1000);return up(...a)};PASTE($i('q-t01'),[F('a.txt','YQ==')]);await W(100);B(r,'できた').click();await W(200);const n=IN().length;await LOAD('todos-t01');B(r,'できた').click();await W(500);return[n,FILES()[0].name]", OK, [0, "a.txt"], None),
    "引き継ぎの資料": ("let g;DL.save=async x=>{g=x;return{status:'saved'}};$i('hand').click();await W(200);return{md:/\\.md$/.test(g.filename),節:['いまの状況','概要','これからやること','待っている返事','まだ分からないこと','段取り','終わったこと'].filter(t=>!g.data.includes('## '+t)),リンク:g.data.includes('[企画書](https://example.com/plan)')}", OK, {"md": True, "節": [], "リンク": True}, None),
    "届かない理由で文が変わる": ("const o=[];for(const s of ['no_session','writers_only','off','available']){CM.canSendToClaude=async()=>s;document.dispatchEvent(new Event('visibilitychange'));await W(100);o.push($i('off').hidden?'':$i('off').textContent)}return{違う:new Set(o).size,つながれば消える:o[3]==='',記録:G('prefs/link').state}", OK, {"違う": 4, "つながれば消える": True, "記録": "available"}, None),
    "使い方は初めて開いたときに出る": ("await W(300);return{出た:G0,閉じた:!$i('guide').open,記録:G('prefs/main').guideSeen}", GUIDE, {"出た": True, "閉じた": True, "記録": True}, None),
    "使い方は2回目からは出ない": ("return G0", GUIDE, False, edit("prefs/main", guideSeen=True)),
    "リンクは名前だけの箇条書き": ("return[...document.querySelectorAll('#about .lk:not(.memos)')].map(u=>[...u.children].map(l=>l.textContent))", OK, [["企画書"], ["#公開講座-準備", "#会場-予約"]], None),
    "概要は7つの項目と備考になる": ("return[...document.querySelectorAll('#about>div>dt')].map(x=>x.textContent)", OK, [*rules.ABOUT, "備考"], None),
    "備考は1件1行の箇条書きで、リンクは横に並ぶ": ("return[...document.querySelectorAll('#about .memos>li')].map(x=>[x.textContent,x.getClientRects().length===1&&x.offsetHeight<40])", OK, [["背景", True], ["版：1.0", True], ["Issue：#7 商標#8 審査", True]],
                            edit("board/main", summary="背景", about=[{"k": "版", "v": "1.0"}, {"k": "Issue", "links": [{"label": "#7 商標", "link": "https://example.com/7"}, {"label": "#8 審査", "link": "https://example.com/8"}]}])),
    "前の版のボードも、7つの項目と備考に分かれる": ("let g;DL.save=async x=>{g=x;return{status:'saved'}};$i('hand').click();await W(200);const o=Object.fromEntries([...document.querySelectorAll('#about>div')].map(d=>[d.firstChild.textContent,d.lastChild.textContent]));return{...o,資料:g.data.includes('**期限**：未記入')&&/### 備考\\n\\n- 背景\\n- \\*\\*版\\*\\*：1.0/.test(g.data)}", OK,
                            {"目的": "未記入", "完了条件": "公開する", "期限": "未記入", "成果物": "未記入", "関連資料URL": "企画書手順書", "関連Slackチャンネル": "#準備", "関連GitHubリポ": "未記入", "備考": "背景版：1.0", "資料": True},
                            edit("board/main", summary="背景", about=[{"k": "版", "v": "1.0"}, {"k": "完了の条件", "v": "公開する"}, {"k": "資料", "links": [{"label": "企画書", "link": "https://example.com/a"}]}, {"k": "資料", "links": [{"label": "手順書", "link": "https://example.com/b"}]}, {"k": "関連チャンネル", "links": [{"label": "#準備", "link": "https://example.com/c"}]}])),
    "やることと段の見出しが上に残り、次の段で入れ替わる": ("document.querySelectorAll('#s-todo details').forEach(d=>d.open=true);const top=document.querySelector('.top'),hd=document.querySelector('.hd'),o=[];for(const g of document.querySelectorAll('#todos .p')){if(g.hidden)continue;const h=g.firstChild;scrollTo({top:scrollY+g.getBoundingClientRect().bottom-400,behavior:'instant'});await W(100);const a=top.getBoundingClientRect().bottom,b=hd.getBoundingClientRect(),c=h.getBoundingClientRect(),x=document.elementFromPoint(c.left+c.width/2,c.top+c.height/2);o.push([h.firstChild.textContent,g.getBoundingClientRect().top<a,Math.abs(b.top-a)<=2,Math.abs(c.top-b.bottom)<=2,h.contains(x)])}return o",
                            OK, [["P0", True, True, True, True], ["P1", True, True, True, True], ["P2", True, True, True, True]], None),
    "どの節の見出しも上に残り、次の節で入れ替わる": ("const pad=document.createElement('div');pad.style.height='1200px';document.querySelector('main').append(pad);const top=document.querySelector('.top'),o=[];for(const q of document.querySelectorAll('main section')){if(q.id==='s-todo'||q.hidden)continue;const h=q.querySelector('h2');q.style.minHeight='500px';scrollTo({top:scrollY+q.getBoundingClientRect().top-60,behavior:'instant'});await W(100);const a=top.getBoundingClientRect().bottom,c=h.getBoundingClientRect(),x=document.elementFromPoint(c.left+c.width/2,c.top+c.height/2);o.push([h.textContent,q.getBoundingClientRect().top<a,Math.abs(c.top-a)<=2,x===h])}return o",
                            OK, [["概要", True, True, True], ["段取り", True, True, True], ["作業記録", True, True, True]], None),
    "すべて閉じると、見ていた行は見えるところに残る": ("const s=$i('shut'),o=[s.disabled];document.querySelectorAll('#s-todo details').forEach(d=>d.open=true);const r=R('申込フォームを作る');r.scrollIntoView({block:'start',behavior:'instant'});scrollBy({top:120,behavior:'instant'});await W(100);s.click();await W(200);const y=r.getBoundingClientRect(),h=r.closest('.p').firstChild.getBoundingClientRect();o.push(document.querySelectorAll('#s-todo details[open]').length,s.disabled,y.top>=h.bottom-2&&y.bottom<innerHeight);r.querySelector('summary').click();await W(100);return[...o,s.disabled]", OK, [False, 0, True, True, False], None),
    "不明は、閉じていても次にすることが見える": ("return $i('unknowns').querySelector('.nxt').textContent", OK, "次にすること：講師に、録画してよいか聞く", None),
    "不明に、分かったことを書いて送れる": ("const r=OPEN(R('録画してよいか'));TY($i('x-u01'),'録画してよい');B(r,'送る').click();await W(500);const x=IN()[0];return{path:x.path,kind:x.kind,state:x.state,届いた:SENT[0].includes('録画してよい'),欄:$i('x-u01').value,札:TAG(r).includes('依頼中')}",
                        OK, {"path": "unknowns/u01", "kind": "found", "state": "sent", "届いた": True, "欄": "", "札": True}, None),
    "不明を、仮の答えで進めて、やめられる": ("const r=OPEN(R('録画してよいか')),o=[];B(r,'仮で進める').click();await W(500);o.push(G('unknowns/u01').assumed,SENT[0].includes('録画はしない'));await DONE();await W(100);o.push(TAG(r).includes('仮で進行中'));B(r,'仮で進めるのをやめる').click();await W(500);return[...o,G('unknowns/u01').assumed,IN().map(x=>x.kind)]",
                        OK, [True, True, True, False, ["assume", "assume"]], None),
    "前の版の不明にも、進め方が出る": ("const r=OPEN(R('古い不明'));const o=[r.querySelector('.nxt').textContent,!!B(r,'仮の答えを考えてもらう')];B(r,'聞く文面を頼む').click();await W(500);return[...o,B(r,'聞く文面を頼む').disabled,SENT.length,IN()[0].kind]",
                        OK, ["次にすること：会場に聞く", True, True, 1, "request"], edit("unknowns/u02", order=2, title="古い不明", text="前の形", who="会場", resolved=False)),
    "分かった不明は、返答を確認するまで残る": ("const r=OPEN(R('録画してよいか'));B(r,'確認しました').click();await W(300);return[TAG(R('録画してよいか')||r).includes('分かった'),$i('unknowns').children.length]", OK, [True, 0], edit("unknowns/u01", resolved=True, reply="案内を直しました", status="waiting")),
    "ページ内の移動の名前に、ボタンの文字が混ざらない": ("return $i('nav').firstChild.textContent", OK, "やること", None),
    "段取りの祝日は days.py と同じ": ("const o=[];for(let y=2022;y<2100;y++)o.push(...[...holidays(y)].sort((a,b)=>a[0]-b[0]).map(([d,t])=>new Date(d*864e5).toISOString().slice(0,10)+t));return o", OK,
                            [f"{d}{t}" for y in range(days.FIRST, days.LAST + 1) for d, t in sorted(days.holidays(y).items())], None),
    "段取りは日付が図、担当が札、備考がアイコン付き": ("const g=[...document.querySelectorAll('#plan .g')].find(x=>x.textContent.includes('会場の返事待ち')),m=g.querySelector('.memo');return{日付:g.querySelector('.t em').textContent,担当:g.querySelector('.who').textContent,備考:m.textContent,印:m.querySelector('svg').getAttribute('aria-label'),祝日:document.querySelector('.offs').textContent,帯:g.querySelectorAll('q').length}", OK,
                            {"日付": "1/6〜1/14", "担当": "会場", "備考": "電話でも聞く", "印": "備考", "祝日": "祝日：1/1 元日、1/11 成人の日、2/11 建国記念の日", "帯": 3}, edit("plan/p02", note="1/11（月）成人の日、電話でも聞く")),
    "初めて開いたときは、前回からの動きを出さない": ("return[$i('s-back').hidden,G('prefs/visit').n,$i('now').hidden]", OK, [True, 2, False], None),
    "あけて開くと、前に開いてからの動きと理由が出る": ("const m=$i('moves');return{隠れている:$i('s-back').hidden,前:$i('ago').textContent,動き:[...m.children].map(x=>x.querySelector('b').textContent),理由:m.querySelector('details').open&&m.querySelector('details p').textContent.startsWith('1/14（木）まで'),区切り:G('prefs/visit').from.n,見た:G('prefs/visit').n}",
                            OK, {"隠れている": False, "前": "前に確認したのは 1/8（4日前）", "動き": ["会場の返事が来ていないことを確かめた"], "理由": True, "区切り": 1, "見た": 2}, edit("prefs/visit", at=VISIT, n=1)),
    "開き直しても動きは残り、見ている間に増えた分も足される": ("const a=$i('moves').children.length,db=await claude.use('db');await db.doc('log/main').update({items:[...G('log/main').items,...'あいうえお'].map(x=>x.text?x:{at:'1/12',text:x})});await W(100);return[a,$i('moves').children.length,$i('backMore').textContent,G('prefs/visit').from.n,G('prefs/visit').n]",
                            OK, [1, 5, "ほかに1件あります。「作業記録」で見られます。", 1, 7], edit("prefs/visit", at=NOW - 60000, n=2, **{"from": {"at": VISIT, "n": 1}})),
    "動きがなければ、前回からの動きを出さない": ("return[$i('s-back').hidden,[...$i('nav').children].map(x=>x.textContent)]", OK, [True, ["やること", "概要", "段取り", "作業記録"]], edit("prefs/visit", at=VISIT, n=2)),
    "いまの位置と残りの数": ("const o=[...$i('way').children].map(x=>[x.firstChild.textContent,x.lastChild.textContent,x.className]);OPEN(R('会場に電話'));B(R('会場に電話'),'できた').click();const a=$i('rest').textContent;await W(500);return{o,a,後:$i('rest').textContent}", OK,
                            {"o": [["企画", "済み", "past5"], ["会場の返事待ち", "1/14まで", "now5"], ["案内を出す", "1/20", ""], ["案内と申込の受付", "1/20から", ""], ["開催", "あと39日", ""]],
                             "a": "残り：やること4件、決めること1件、返事待ち1件、分からないこと1件", "後": "残り：やること3件、決めること1件、返事待ち1件、分からないこと1件"}, None),
    "文字が極太にならない": ("return[...document.body.querySelectorAll('*')].filter(e=>getComputedStyle(e).fontWeight>700).map(e=>e.className||e.tagName)", OK, [], None),
    "返事が来たら、貼り付けて押すと届く": ("const r=OPEN(R('仮予約の可否')),b=B(r,'返事が来た'),案内=r.textContent.includes('届いた返事を下の欄に貼り付ける')&&r.textContent.includes('そのあと：取れたら');b.click();await W(200);const 空=[IN().length,r.textContent.includes('先に、届いた返事を'),document.activeElement.id];TY($i('q-w01'),'14時から使えます');b.click();await W(700);const 段階=STEP(r),印=r.querySelector('.did').textContent,札=TAG(r);const db=await DONE();await db.doc('waits/w01').update({status:'waiting',reply:'次は案内を仕上げます。'});await W(100);const 残る=!r.closest('#past');B(r,'確認しました').click();await W(100);Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'));await W(200);return{案内,空,本文:SENT[0].includes('14時から使えます'),種類:IN()[0].kind,done:G('waits/w01').done,段階,印,札:札.includes('受け取った'),残る,後:!!r.closest('#past'),見出し:$i('waits').textContent}",
                            OK, {"案内": True, "空": [0, True, "q-w01"], "本文": True, "種類": "answer", "done": True, "段階": "✓ 保存✓ Claudeに届いた… 反映待ち", "印": "✓受け取った", "札": True, "残る": True, "後": True, "見出し": ""}, None),
    "返事が来たを押しても画面が動かない": (STILL.replace("できた|決める", "返事が来た") % ("仮予約の可否", "TY($i('q-w01'),'可');"), SLOW, {"動いた回数": 0}, None),
    "返事が来ないときは、催促を頼める": ("const r=OPEN(R('仮予約の可否'));B(r,'催促の文面を頼む').click();await W(500);return[SENT[0].includes('催促の文面を作って'),IN()[0].kind,G('waits/w01').done,B(r,'催促の文面を頼む').disabled]", OK, [True, "request", False, True], None),
    "前の版の待っている返事も見える": ("return $i('waits').textContent", OK, "待ち相手からの返事返事が来たら、Claudeのチャットに貼り付けてください。会場可否 1/14（木）まで", {**{k: v for k, v in SAMPLE.items() if k != "waits/w01"}, "board/main": {**SAMPLE["board/main"], "waits": [{"who": "会場", "what": "可否", "due": "2027-01-14"}]}}),
    "P0からP2の振り分けがコードと同じ": ("return[...document.querySelectorAll('#todos .p')].map(g=>[...g.querySelectorAll('li.row')].length)", OK, "level", None),
}


@contextlib.contextmanager
def held(page):
    """ファイルの読み込みは早送りの時計では終わらない。本当の時間で動かし、結果が出るまで読み込み完了を待たせる"""
    end = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/hold":
                end.wait(60)
            if self.path == "/end":
                end.set()
            body = page.read_bytes() if self.path == "/" else b""
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{s.server_port}/"
        finally:
            end.set()
            s.shutdown()


def run(js, cm, data, folder):
    page, real = folder / "t.html", "LOAD(" in js
    board.preview(data or SAMPLE, page, "2027-01-12")
    t = page.read_text(encoding="utf-8")
    for a, b in (("n==='db'?db:null", "n==='db'?db:n==='downloads'?window.DL:n==='assets'?AS:window.CM"), ("const PREVIEW='previewStore' in window;", "const PREVIEW=false;")):
        assert t.count(a) == 1, "画面のコードが変わり、試験のつなぎ方が合わない：" + a
        t = t.replace(a, b)
    i = t.index("<script>")
    t = t[:i] + "<script>window.SENT=[];window.DL={};" + TOOLS + "window.CM=" + cm + "</script>" + t[i:]
    t = t.replace("</body>", "<script>setTimeout(async()=>{let o;try{$i('start').click();o=await(async()=>{" + js + "})()}catch(e){o='止まった：'+e}const p=document.createElement('pre');p.id='OUT';p.textContent=JSON.stringify(o);document.body.append(p);if(location.protocol==='http:')fetch('/end')},800)</script>" + ('<img src="/hold" alt="">' if real else "") + "</body>")
    page.write_text(t, encoding="utf-8")
    cmd = [CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--window-size=960,900", f"--user-data-dir={folder / 'u'}", "--dump-dom"]
    with held(page) if real else contextlib.nullcontext(page.as_uri()) as url:
        out = subprocess.run(cmd + ([] if real else ["--virtual-time-budget=15000"]) + [url], capture_output=True, timeout=90).stdout.decode("utf-8", "replace")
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
                        lv = [rules.level(d, datetime.date(2027, 1, 12)) for p, d in SAMPLE.items() if p.startswith(("todos/", "decisions/")) and not rules.finished(p, d)]
                        want = [lv.count(i) for i in range(3)]
                    if isinstance(want, dict) and isinstance(got, dict):
                        got = {k: got.get(k) for k in want}
                    self.assertEqual(got, want)


if __name__ == "__main__":
    unittest.main()
