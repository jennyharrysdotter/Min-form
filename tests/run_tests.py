#!/usr/bin/env python3
"""Min Form – körbara regressionstester.

Kör:  python3 tests/run_tests.py            (alla tester)
      python3 tests/run_tests.py T05 T12    (valda tester)

Kräver Python 3 och Playwright med Chromium (pip install playwright && playwright install chromium).
Testerna startar en lokal webbserver för repot, använder bara påhittad data och blockerar
alla anrop till internet. Ingen riktig AI, Google, Nightscout eller Open Food Facts anropas.
Testernas ID och beskrivning finns i TESTS.md.
"""
import http.server, os, re, socketserver, sys, threading, time, collections, functools
from playwright.sync_api import sync_playwright

ROOT = os.environ.get("MINFORM_ROOT") or os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=ROOT)
    class Server(socketserver.ThreadingTCPServer):
        daemon_threads = True
        def handle_error(self, *a):
            pass  # avbrutna bildladdningar när testsidan stängs
    httpd = Server(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, "http://127.0.0.1:%d/index.html" % httpd.server_address[1]


class Fail(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Fail(msg)


TESTS = collections.OrderedDict()


def test(tid, title):
    def deco(fn):
        TESTS[tid] = (title, fn)
        return fn
    return deco


# ---------- hjälpfunktioner ----------
DAY = 864e5


def boot(pg, url, prefs=None, setup=None):
    """Tom app → valfri data i db → omladdning. prefs är ett JS-objekt som text."""
    pg.goto(url)
    pg.wait_for_timeout(500)
    pg.evaluate("() => localStorage.clear()")
    pg.reload()
    pg.wait_for_timeout(500)
    if prefs:
        pg.evaluate("p => localStorage.setItem('minform_prefs', JSON.stringify(p))", prefs)
    if setup:
        pg.evaluate("(() => {" + setup + "; save();})")
        pg.reload()
        pg.wait_for_timeout(700)


def hist_js(entries_by_days):
    """entries_by_days: list of (daysAgo, [ (name, [(kg,reps),..], feel|None) ])"""
    parts = []
    for days, entries in entries_by_days:
        es = []
        for name, sets, feel in entries:
            ss = ",".join("{kg:'%s',reps:'%s',done:true}" % (k, r) for k, r in sets)
            es.append("{name:%r,%ssets:[%s]}" % (name, ("feel:%r," % feel) if feel else "", ss))
        parts.append("{date:new Date(Date.now()-%s*864e5).toISOString(),name:'Testpass',entries:[%s]}" % (days, ",".join(es)))
    return "db.history=[" + ",".join(parts) + "]"


def plan(pg, name, rng, sets=3):
    return pg.evaluate("a => { const r = smartPlanCalc([a[0], a[2], a[1]]); return r ? {kg:Number(r.kg), reps:Number(r.reps), why:r.why} : null }", [name, rng, sets])


# ---------- tester ----------
@test("T01", "Inga dubbla funktionsnamn i index.html")
def t01(pg, url):
    s = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    c = collections.Counter(re.findall(r"function\s+([A-Za-z_$][\w$]*)\s*\(", s))
    dup = [n for n, k in c.items() if k > 1]
    check(not dup, "dubbla funktionsnamn: %s" % dup)


@test("T02", "Appen startar utan JavaScript-fel i alla huvudvyer")
def t02(pg, url):
    boot(pg, url)
    for v in ["home", "food", "train", "history", "body", "more"]:
        pg.evaluate("v => show(v)", v)
        pg.wait_for_timeout(250)


@test("T03", "Veckoräkningen räknar styrkepass i innevarande vecka")
def t03(pg, url):
    boot(pg, url, setup=hist_js([(0, [("Knäböj", [(50, 8)], None)])]))
    r = pg.evaluate("() => weekStatus()")
    check(r["str"] == 1, "förväntade 1 styrkepass, fick %s" % r)


@test("T04", "Progression: höj vikten när minst 2 av 3 set nått toppen av intervallet")
def t04(pg, url):
    boot(pg, url, setup=hist_js([(3, [("Bänkpress", [(40, 10), (40, 10), (40, 9)], "ok")])]))
    r = plan(pg, "Bänkpress", "8–10")
    check(r and r["kg"] > 40 and r["reps"] == 8, "förväntade högre vikt och 8 reps, fick %s" % r)


@test("T05", "Pigg dag staplar inte en extra rep ovanpå repsökningen")
def t05(pg, url):
    boot(pg, url, setup=hist_js([(3, [("Sidolyft", [(4, 10)] * 3, "ok")])]) + ";db.dayForm={[localDate()]:'fresh'}")
    r = plan(pg, "Sidolyft", "10–12")
    check(r and r["kg"] == 4 and r["reps"] == 11, "förväntade 4 kg × 11, fick %s" % r)


@test("T06", "Sliten dag: högst ett rimligt viktsteg nedåt, ingen dubbel sänkning")
def t06(pg, url):
    boot(pg, url, setup=hist_js([(3, [("Sidolyft", [(4, 10)] * 3, "ok"), ("Knäböj", [(40, 8)] * 3, "ok")])]) + ";db.dayForm={[localDate()]:'tired'}")
    a = plan(pg, "Sidolyft", "10–12")
    check(a and a["kg"] == 4, "4 kg-hantlar ska behållas när nästa steg är för stort, fick %s" % a)
    b = plan(pg, "Knäböj", "8–10")
    check(b and 33 <= b["kg"] < 40, "knäböj 40 kg ska sänkas ett steg (minst 5 och högst 16 procent), fick %s" % b)


@test("T07", "Kroppsvikt (0 kg) följs upp med reps, aldrig med vikt")
def t07(pg, url):
    boot(pg, url, setup=hist_js([(3, [("Benlyft", [(0, 10)] * 3, "ok"), ("Benlyft B", [(0, 8)] * 3, "ok")])]))
    a = plan(pg, "Benlyft", "8–10")
    check(a and a["kg"] == 0 and a["reps"] == 10, "förväntade 0 kg × 10, fick %s" % a)
    b = plan(pg, "Benlyft B", "8–10")
    check(b and b["kg"] == 0 and b["reps"] == 9, "förväntade 0 kg × 9, fick %s" % b)


@test("T08", "Hantelövningar: vikt per hantel, utrustning känns igen, volym räknar båda hantlarna")
def t08(pg, url):
    boot(pg, url, setup=hist_js([(2, [("Hantelpress på plan bänk", [(15, 8)], None), ("Bänkpress", [(40, 8)], None)])]))
    r = pg.evaluate("() => ['Bulgarian split squat','Bicepscurl med vrid','Hantelpress på plan bänk','Enarms hantelrodd','Bänkpress'].map(n => [equipOf(n), isDbPair(n)])")
    check(r[0] == ["db", True] and r[1] == ["db", True] and r[2] == ["db", True], "hantelövningar känns inte igen: %s" % r)
    check(r[3] == ["db", False], "enarmsövning ska inte räknas som par: %s" % r[3])
    check(r[4][0] == "bar", "bänkpress ska vara skivstång: %s" % r[4])
    v = pg.evaluate("() => sessionVolume(db.history[0])")
    check(v == 560, "volym ska vara 15·8·2 + 40·8 = 560, fick %s" % v)
    check("per hantel" in pg.evaluate("() => aiBase()"), "AI:n får inte veta att hantelvikt anges per hantel")


@test("T09", "Utrustning kan väljas per övning och styr tolkningen")
def t09(pg, url):
    boot(pg, url)
    pg.evaluate("() => setEquip('Bulgarian split squat','bar')")
    check(pg.evaluate("() => equipOf('Bulgarian split squat')") == "bar", "överstyrning gäller inte")
    pg.evaluate("() => setEquip('Bulgarian split squat','')")
    check(pg.evaluate("() => equipOf('Bulgarian split squat')") == "db", "återställning fungerar inte")


@test("T10", "Egna muskelgrupper räknas, även för tidigare pass")
def t10(pg, url):
    boot(pg, url, setup=hist_js([(2, [("Turkish get-up", [(10, 5), (10, 5)], None)])]))
    check(pg.evaluate("() => mgUnknown()") == ["Turkish get-up"], "okänd övning listas inte")
    pg.evaluate("() => { openMuscles('Turkish get-up'); musTap('Axlar'); musSave(); }")
    n = pg.evaluate("() => muscleSets(Date.now()-7*864e5, Date.now()+1)['Axlar']")
    check(n == 2, "2 set ska räknas på Axlar, fick %s" % n)
    check(pg.evaluate("() => mgUnknown()") == [], "övningen listas fortfarande som okänd")


AI_MOCK = """window.__p=[];window.aiCall=async(base,user,json)=>{window.__p.push(user);
if(!json)return "Styrkepass för överkropp med fokus på axlar och bröst\\n- Hantelpress 15 kg\\n- Sidolyft 10 kg";
return {name:'Testpass',why:'x',exercises:[{name:'Knäböj i smithmaskin',sets:3,reps:'8–10',kg:'50'},{name:'Hantelpress på plan bänk',sets:3,reps:'8–10',kg:'15'},{name:'Bröststödd rodd',sets:3,reps:'8–10',kg:'15'},{name:'Militärpress',sets:3,reps:'8–10',kg:'20'},{name:'Face pull',sets:3,reps:'12',kg:'30'}]}}"""


@test("T11", "Önskemål om överkropp går före variationsmönstret – inga benövningar")
def t11(pg, url):
    boot(pg, url, setup="localStorage.setItem('minform_ai',JSON.stringify({key:'sk-test'}));db.train={mode:'dynamic',archive:[]};" + hist_js([(3, [("Bänkpress", [(40, 8)], None)])]))
    pg.evaluate("() => {" + AI_MOCK + "; show('train'); trainModeRender(); }")
    pg.wait_for_timeout(300)
    pg.fill("#aiWish", "Överkropp")
    pg.evaluate("() => aiWorkout()")
    pg.wait_for_timeout(1200)
    prompt = pg.evaluate("() => window.__p[window.__p.length-1]")
    check("ÖVERKROPPSPASS" in prompt, "prompten säger inte att benövningar är förbjudna")
    body = pg.inner_text("#aiBody")
    check("Knäböj" not in body and "Hantelpress" in body, "benövning finns kvar i överkroppspasset")


@test("T12", "Coachens dagsråd kan bli dagens pass och styr dynamiskt pass")
def t12(pg, url):
    boot(pg, url, setup="localStorage.setItem('minform_ai',JSON.stringify({key:'sk-test'}));" + hist_js([(4, [("Bänkpress", [(40, 8)], None)])]))
    pg.evaluate("() => {" + AI_MOCK + "; askCoachDay(); }")
    pg.wait_for_timeout(1200)
    check("Gör passet som coachen föreslår" in pg.inner_text("#aiActions"), "knappen för att bygga passet saknas")
    pg.click("text=Gör passet som coachen föreslår")
    pg.wait_for_timeout(1500)
    check("Dagens råd från coachen" in pg.evaluate("() => window.__p[window.__p.length-1]"), "dynamiskt pass får inte coachens råd")
    check(pg.evaluate("() => db.train.mode") == "dynamic", "läget byts inte till dynamiskt")
    check(pg.evaluate("() => [coachIsRest('Vila idag\\n- promenad'), coachIsRest('Styrkepass för ben')]") == [True, False], "vilodag känns inte igen")


@test("T13", "Blodsocker: senaste värdet väljs oavsett tidsformat och posttyp")
def t13(pg, url):
    boot(pg, url)
    cases = [
        "[{sgv:103,date:Date.now()-60000},{sgv:110,date:Date.now()-26*3600e3}]",
        "[{sgv:110,date:Date.now()-26*3600e3},{sgv:103,date:Math.round((Date.now()-60000)/1000)}]",
        "[{sgv:110,date:Date.now()-26*3600e3},{sgv:103,dateString:new Date(Date.now()-60000).toISOString()}]",
        "[{sgv:110,type:'sgv',date:Date.now()-26*3600e3},{sgv:103,type:'annan',date:Date.now()-60000}]",
    ]
    for c in cases:
        r = pg.evaluate("""a => { localStorage.setItem('minform_ns', JSON.stringify({url:'https://ns.example'}));
            window._bg=null; window._bgP=null;
            window.fetch = async () => ({ok:true, status:200, json: async () => eval(a)});
            return Promise.resolve(nsGet(true)).then(b => [Math.round(b.mmol*10)/10, Math.round((Date.now()-b.t)/60000)]) }""", c)
        check(r == [5.7, 1], "fel värde för %s: %s" % (c[:40], r))


@test("T14", "Gamla blodsockervärden visas med datum och tydligt besked")
def t14(pg, url):
    boot(pg, url, setup="localStorage.setItem('minform_ns',JSON.stringify({url:'https://ns.example'}))")
    txt = pg.evaluate("() => { window._bg={mmol:6.2,arrow:'→',trend:'stabilt',t:Date.now()-2525*6e4}; const d=document.createElement('div'); d.innerHTML=bgHtml(); return d.textContent }")
    check("senaste värdet" in txt and "Nightscout har inte fått några nya värden" in txt, "besked saknas: %s" % txt)


@test("T15", "Klockdata: sömnfaser ger beräknad sömnpoäng, fel från Google visas begripligt")
def t15(pg, url):
    boot(pg, url, prefs={"mods": {"watch": True}})
    today = pg.evaluate("() => localDate()")
    ok = {"ok": True, "v": 4, "days": {today: {"rhr": 60, "hrv": 40, "sleepMin": 420, "steps": 5000, "sl": {"deep": 80, "rem": 100, "light": 240, "awake": 30, "period": 450, "fall": 10, "wakes": 2}}}, "exercises": [], "errors": []}
    bad = {"ok": True, "v": 4, "days": {}, "exercises": [], "errors": ["vilopuls: Token: 400 invalid_grant Token has been expired or revoked."]}
    js = """r => { localStorage.setItem('minform_gh', JSON.stringify({url:'https://gh.example/exec', key:'k'}));
        window.fetch = async () => ({text: async () => JSON.stringify(r)}); return ghSync(true).then(() => 0) }"""
    pg.evaluate(js, ok)
    w = pg.evaluate("() => db.wellness[localDate()]")
    check(w.get("sleepEst") == 1 and 1 <= w.get("sleepScore", 0) <= 100, "ingen beräknad sömnpoäng: %s" % w)
    pg.evaluate(js, bad)
    line = pg.evaluate("() => ghLine()")
    check("inloggningen har gått ut" in line, "begripligt felbesked saknas: %s" % line)


@test("T16", "Klockdata hämtas igen under dagen efter 30 minuter")
def t16(pg, url):
    boot(pg, url)
    if time.localtime().tm_hour < 6:
        return  # regeln gäller från kl 06
    r = pg.evaluate("""() => { const out=[]; for (const m of [10,40]) { localStorage.setItem('minform_gh', JSON.stringify({url:'u',key:'k',at:new Date(Date.now()-m*6e4).toISOString()}));
        db.wellness={[localDate()]:{sleepMin:400,hrv:20}}; out.push(ghDue()) } return out }""")
    check(r == [False, True], "förväntade [false,true], fick %s" % r)


@test("T17", "Misstänkt rekord markeras och kan rättas")
def t17(pg, url):
    boot(pg, url, setup=hist_js([(2, [("Bicepscurl med vrid", [(10, 6)] * 3, "ok")]), (9, [("Bicepscurl med vrid", [(90, 8), (9, 8)], None)]), (16, [("Bicepscurl med vrid", [(8, 10), (8, 10)], None)])]))
    check(pg.evaluate("() => pbOdd('Bicepscurl med vrid', pbFor('Bicepscurl med vrid', false))"), "90 kg flaggas inte")
    pg.on("dialog", lambda d: d.accept("9"))
    pg.evaluate("() => pbEdit('Bicepscurl med vrid')")
    pg.wait_for_timeout(300)
    b = pg.evaluate("() => pbFor('Bicepscurl med vrid', false)")
    check(b["kg"] == 10, "rekordet räknas inte om efter rättning: %s" % b)


@test("T18", "Avstängd blodsockermodul visar inget blodsocker")
def t18(pg, url):
    boot(pg, url, prefs={"mods": {"bg": False}}, setup="localStorage.setItem('minform_ns',JSON.stringify({url:'https://ns.example'}))")
    r = pg.evaluate("() => [JSON.stringify(nsCfg()), bgBlock({n:5,s:6,e:5,mn:5,mx:6})]")
    check(r == ["{}", ""], "blodsocker syns trots avstängd modul: %s" % r)


@test("T19", "Säkerhetskopian innehåller inga nycklar eller adresser till kopplingar")
def t19(pg, url):
    boot(pg, url, setup="localStorage.setItem('minform_ai',JSON.stringify({key:'sk-HEMLIG-TEST'}));localStorage.setItem('minform_ns',JSON.stringify({url:'https://ns.example',tok:'HEMLIGTOKEN'}));localStorage.setItem('minform_gh',JSON.stringify({url:'https://gh.example',key:'HEMLIGNYCKEL'}))")
    j = pg.evaluate("() => JSON.stringify(db)")
    for secret in ["HEMLIG-TEST", "HEMLIGTOKEN", "HEMLIGNYCKEL", "ns.example", "gh.example"]:
        check(secret not in j, "säkerhetskopian innehåller %s" % secret)


@test("T20", "Mörkt läge: ljust är standard, mörkt går att välja")
def t20(pg, url):
    boot(pg, url)
    check(not pg.evaluate("() => document.documentElement.classList.contains('dark')"), "mörkt läge är på utan att det valts")
    pg.evaluate("() => setTheme('dark')")
    check(pg.evaluate("() => document.documentElement.classList.contains('dark')"), "mörkt läge slås inte på")


@test("T21", "Sparat pass kan redigeras, nytt set ärver vikt, eget pass töms efter spara")
def t21(pg, url):
    boot(pg, url, setup="db.programs.EGET={name:'Eget pass',ex:[['Bänkpress',2,'8–10'],['Rodd',3,'10']]};db.session={};db.draft={EGET:{}};db.train={mode:'own',archive:[]};db.savedPasses=[]")
    pg.on("dialog", lambda d: d.accept("Testpass"))
    pg.evaluate("() => { show('train'); $('which').value='EGET'; render(); put('EGET',0,1,'kg','45'); put('EGET',0,1,'reps','8'); adjustSets('EGET',0,1); }")
    st = pg.evaluate("() => db.draft.EGET[0][2]")
    check(st and st.get("kg") == "45" and st.get("reps") == "8", "nytt set ärver inte: %s" % st)
    pg.evaluate("() => saveAsPass()")
    pg.wait_for_timeout(300)
    check(pg.evaluate("() => db.programs.EGET.ex.length") == 0, "eget pass töms inte efter spara")
    pg.evaluate("() => { libEdit(db.savedPasses[0].id); leDo(0,'more'); leDo(1,'del'); leSave(); }")
    ex = pg.evaluate("() => db.savedPasses[0].ex")
    check(ex == [["Bänkpress", 4, "8–10"]], "redigering sparas inte rätt: %s" % ex)


@test("T22", "Säkerhetstext om blodsocker och dosering finns i AI-instruktionerna")
def t22(pg, url):
    boot(pg, url)
    t = pg.evaluate("() => COACH_SAFE + aiBase()")
    check("Välj aldrig typ av träning idag utifrån blodsocker" in t, "regeln om blodsocker saknas")
    check("insulin" in t, "regeln om insulin/dosering saknas")


@test("T23", "Dagsformsrutan förklarar när värde saknas")
def t23(pg, url):
    boot(pg, url, prefs={"mods": {"watch": True}}, setup="localStorage.setItem('minform_gh',JSON.stringify({url:'u',key:'k',ver:4}));db.wellness={[localDate()]:{rhr:60,hrv:40,sleepMin:400}}")
    check(pg.evaluate("() => readyHint()") == "Beräknas efter 4 nätter (1 av 4)", "fel text: %s" % pg.evaluate("() => readyHint()"))


EQ_MOCK = """window.__p=[];window.aiCall=async(base,user,json)=>{window.__p.push(user);
return {name:'Helkropp',why:'Vikter efter dagsform och blodsocker. Bra variation.',exercises:[{name:'Knäböj i smithmaskin',sets:3,reps:'6–8',kg:'52.5',note:'Öka till 52,5 kg om dagsform och blodsocker tillåter.'},{name:'Hantelpress på plan bänk',sets:3,reps:'8–10',kg:'15',note:'Om blodsockret är lågt, ta det lugnt.'},{name:'Skivstångsrodd',sets:3,reps:'8–10',kg:'45',note:'Strikt form.'},{name:'Sidolyft med kabel',sets:3,reps:'10',kg:'5'},{name:'Bulgarian split squat (med kroppsvikt)',sets:3,reps:'8–10'}]}}"""


@test("T24", "Utrustning i önskemålet är ett krav – ingen smithmaskin om den inte valts")
def t24(pg, url):
    boot(pg, url, setup="localStorage.setItem('minform_ai',JSON.stringify({key:'sk-test'}));db.train={mode:'dynamic',archive:[]};" + hist_js([(3, [("Bänkpress", [(40, 8)], None)])]))
    pg.evaluate("() => {" + EQ_MOCK + "; show('train'); trainModeRender(); }")
    pg.wait_for_timeout(300)
    pg.fill("#aiWish", "Helkropp, skivstång, hantlar, kabel, kroppsvikt")
    pg.evaluate("() => aiWorkout()")
    pg.wait_for_timeout(1500)
    ps = pg.evaluate("() => window.__p")
    check("använd ENDAST skivstång, hantlar, kabel, kroppsvikt" in ps[0] and "smithmaskin" in ps[0].split("UTRUSTNING:")[1][:200], "prompten begränsar inte utrustningen")
    check(len(ps) == 2 and "Knäböj i smithmaskin" in ps[1], "inget nytt försök när fel utrustning föreslogs")
    body = pg.inner_text("#aiBody")
    check("smithmaskin" not in body.lower(), "smithmaskin finns kvar i förslaget")
    check("Skivstångsrodd" in body and "Sidolyft med kabel" in body and "Bulgarian" in body, "tillåtna övningar togs bort")
    r = pg.evaluate("() => [wishEquip('Överkropp').allow, [...wishEquip('Maskiner, inte smithmaskin').deny], eqOk('Knäböj i smithmaskin', wishEquip('hantlar utan smithmaskin'))]")
    check(r == [None, ["smith"], False], "tolkningen av önskemål är fel: %s" % r)


@test("T25", "Blodsockerhistoriken skickas med till dynamiskt pass och säkerhetsregeln följer med")
def t25(pg, url):
    boot(pg, url, setup="localStorage.setItem('minform_ai',JSON.stringify({key:'sk-test'}));localStorage.setItem('minform_ns',JSON.stringify({url:'https://ns.example'}));db.train={mode:'dynamic',archive:[]};" + hist_js([(3, [("Bänkpress", [(40, 8)], None)])]) + ";db.history[0].bg={n:20,s:8.1,e:5.2,mn:5.0,mx:8.3,sd:'down'}")
    pg.evaluate("() => {" + EQ_MOCK + "; window.fetch=async()=>({ok:true,status:200,json:async()=>[]}); show('train'); trainModeRender(); }")
    pg.wait_for_timeout(300)
    pg.evaluate("() => aiWorkout()")
    pg.wait_for_timeout(1500)
    p = pg.evaluate("() => window.__p[0]")
    check("[blodsocker: start 8.1" in p, "blodsockerhistoriken saknas i prompten")
    check("Nämn aldrig blodsocker" not in p, "prompten förbjuder blodsocker")
    check("blodsocker" in pg.inner_text("#aiBody").lower(), "AI:ns text om blodsocker togs bort")
    check("insulin" in pg.evaluate("() => aiBase()"), "regeln om insulin/dosering saknas i AI-instruktionen")


@test("T26", "Dynamiska pass varierar: nytt mönster per förslag, kontroll mot upprepning även med önskemål")
def t26(pg, url):
    boot(pg, url, setup="localStorage.setItem('minform_ai',JSON.stringify({key:'sk-test'}));db.train={mode:'dynamic',archive:[]};" + hist_js([(2, [("Bänkpress", [(40, 8)], None), ("Knäböj", [(50, 8)], None), ("Skivstångsrodd", [(40, 8)], None), ("Militärpress", [(25, 8)], None)])]))
    pg.evaluate("""() => { window.__p=[]; window.aiCall=async(b,u,j)=>{window.__p.push(u);
        return {name:'P',why:'x',exercises:[{name:'Bänkpress',sets:3,reps:'8'},{name:'Knäböj',sets:3,reps:'8'},{name:'Skivstångsrodd',sets:3,reps:'8'},{name:'Militärpress',sets:3,reps:'8'},{name:'Hammercurl',sets:3,reps:'10'}]}}; show('train'); trainModeRender(); }""")
    pg.wait_for_timeout(300)
    pg.fill("#aiWish", "Helkropp, hantlar, skivstång")
    pg.evaluate("() => aiWorkout()")
    pg.wait_for_timeout(1200)
    ps = pg.evaluate("() => window.__p")
    check(len(ps) == 2 and "VIKTIGT: Ditt förra förslag upprepade" in ps[1], "ingen kontroll mot upprepning när önskemål finns")
    pg.evaluate("() => aiWorkout()")
    pg.wait_for_timeout(1200)
    ps = pg.evaluate("() => window.__p")
    pat = [re.search(r"mönster ([A-E]):", x).group(1) for x in (ps[0], ps[2])]
    check(pat[0] != pat[1], "samma mönster två förslag i rad: %s" % pat)
    check("Hammercurl" in ps[2].split("Övningar från de senaste passen:")[1][:400], "förra förslaget räknas inte vid 'Ge ett annat förslag'")
    lists = [x.split("ordningen betyder ingenting): ")[1].split(".\n")[0] for x in (ps[0], ps[2])]
    a0, a1 = lists[0].split(", "), lists[1].split(", ")
    check(len(a0) > 50 and a0[:10] != a1[:10] and len(set(a0) & set(a1)) > 0.9 * len(a0), "övningslistan blandas inte")
    check(pg.evaluate("() => db.varyN") == 2, "räknaren för mönster sparas inte")


def main(argv):
    want = [a.upper() for a in argv] or list(TESTS)
    httpd, url = serve()
    passed = failed = 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        for tid in want:
            if tid not in TESTS:
                print("?? %s finns inte" % tid)
                continue
            title, fn = TESTS[tid]
            ctx = b.new_context(viewport={"width": 412, "height": 915})
            ctx.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
            try:
                fn(pg, url)
                check(not errs, "JavaScript-fel: %s" % errs[:2])
                print("OK    %s  %s" % (tid, title))
                passed += 1
            except Exception as e:
                print("FEL   %s  %s\n      %s" % (tid, title, str(e).split("\n")[0][:300]))
                failed += 1
            ctx.close()
        b.close()
    httpd.shutdown()
    print("\n%d godkända, %d fel" % (passed, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
