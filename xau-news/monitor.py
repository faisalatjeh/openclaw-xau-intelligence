"""Read latest.json, monitor public releases and maintain a separate UTC ledger."""
import argparse
import json
from http.client import HTTPException
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime,timezone
from html import escape
from pathlib import Path
from news import ROOT,scan
import sources
import panel

CODES={"nonfarm-payrolls":"NFP","cpi-mm":"CPI","core-cpi-mm":"CPI",
       "pce-price-index-mm":"PCE","core-pce-price-index-mm":"PCE",
       "fed-interest-rate-decision":"FOMC","fomc-statement":"FOMC",
       "fomc-economic-projections":"FOMC","fomc-press-conference":"PRESS"}
DIRECTIONS={"TEKANAN_NAIK":"NAIK","TEKANAN_TURUN":"TURUN","NAIK":"NAIK","TURUN":"TURUN"}


def utc(t):
    return datetime.fromtimestamp(t,timezone.utc).isoformat()


def setup(db):
    panel.setup(db)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS official(kind TEXT,day TEXT,known INTEGER,body TEXT,
       PRIMARY KEY(kind,day,known));
    CREATE TABLE IF NOT EXISTS health(kind TEXT PRIMARY KEY,checked INTEGER,error TEXT);
    CREATE TABLE IF NOT EXISTS alerts(symbol TEXT,at INTEGER,kind TEXT,stage TEXT,seen INTEGER,
       PRIMARY KEY(symbol,at,kind,stage));
    CREATE TABLE IF NOT EXISTS outlook(symbol TEXT,at INTEGER,kind TEXT,phase TEXT,seen INTEGER,
       direction TEXT,PRIMARY KEY(symbol,at,kind,phase));
    CREATE TABLE IF NOT EXISTS outcomes(symbol TEXT,at INTEGER,kind TEXT,h INTEGER,side TEXT,
       PRIMARY KEY(symbol,at,kind,h));
    CREATE TABLE IF NOT EXISTS daily(symbol TEXT,at INTEGER,kind TEXT,body TEXT,
       PRIMARY KEY(symbol,at,kind));
    """)


def capture(db,kind,future,now):
    try:
        item=future.result()
        day=item["date"]
        if day>utc(now)[:10]:
            raise ValueError("Future release")
        body=json.dumps(item,sort_keys=True,allow_nan=False)
        old=db.execute("SELECT body FROM official WHERE kind=? AND day=? ORDER BY known DESC LIMIT 1",
                       (kind,day)).fetchone()
        if not old or old[0]!=body:
            db.execute("INSERT OR IGNORE INTO official VALUES(?,?,?,?)",(kind,day,now,body))
        error=None
    except (OSError,ValueError,TypeError,IndexError,KeyError,RuntimeError,HTTPException) as exc:
        error=type(exc).__name__
    db.execute("INSERT OR REPLACE INTO health VALUES(?,?,?)",(kind,now,error))


def evidence(db,kind,at,now,items):
    if at>now or kind=="PRESS":
        return None
    rows=db.execute("""SELECT known,body FROM official WHERE kind=? AND day=?
        AND known>=? AND known<=? ORDER BY known""",(kind,utc(at)[:10],at,now)).fetchall()
    if not rows:
        return dict(status="BELUM_COCOK")
    known,raw=rows[-1]
    data=json.loads(raw)
    status="TERSEDIA"
    values=data.get("values",{})
    checks={}
    for k,v in values.items():
        actual=items.get(k,{}).get("actual")
        checks[k]="BELUM_ADA" if actual is None else "COCOK" if abs(v-actual)<1e-6 else "BERBEDA"
    if "BERBEDA" in checks.values():
        status="PERIKSA_ANGKA_DAN_SATUAN"
    return dict(status=status,known=known,changes=len(rows)-1,checks=checks,**data)


def save_outlook(db,key,phase,seen,direction):
    if direction in DIRECTIONS:
        db.execute("INSERT OR IGNORE INTO outlook VALUES(?,?,?,?,?,?)",
                   (*key,phase,seen,DIRECTIONS[direction]))


def process(db,report,now):
    stamp=report["asof"]
    if report.get("execution") is not False or not 0<=now-stamp<=45:
        raise ValueError("Missing or stale observer")
    symbol=report["symbol"]
    upcoming=[]
    notices=[]
    active=set()
    for event in report["events"]:
        at=int(datetime.fromisoformat(event["utc"]).timestamp())
        left=at-now
        items={i["code"]:i for i in event["items"]}
        groups=sorted({CODES[k] for k in items if k in CODES})
        for kind in groups:
            key=(symbol,at,kind)
            if -1800<=left<=120:
                active.add("FOMC" if kind=="PRESS" else kind)
            stage=next((label for delta,label in ((86400,"24j"),(3600,"60m"),(900,"15m"),(300,"5m"))
                        if 0<left<=delta and delta-left<60),None)
            if -60<left<=0:
                stage="JADWAL_RILIS"
            if stage and db.execute("INSERT OR IGNORE INTO alerts VALUES(?,?,?,?,?)",
                                    (*key,stage,now)).rowcount:
                notices.append(dict(symbol=symbol,kind=kind,stage=stage,utc=utc(at)))
            if left>=300 and left<360 and event["bias"] not in ("TANPA_SNAPSHOT_VALID","KALENDER_BERUBAH"):
                if kind=="CPI":
                    guess=event.get("cpi") or {}
                    if guess.get("status")=="EKSPERIMENTAL":
                        save_outlook(db,key,"PRA_5M",now,guess.get("gold"))
                if kind=="NFP":
                    for run in (event.get("nfp") or {}).get("snapshots",[]):
                        if run["lead_minutes"]==5:
                            save_outlook(db,key,"PRA_5M",now,run["gold_hypothesis"])
            if -60<left<=0 and stamp>=at and len(groups)==1:
                if kind in ("NFP","CPI","PCE"):
                    save_outlook(db,key,"PASCA_60D",now,event["bias"])
                elif event["bias"]=="FOMC_REVIEW":
                    context=(event.get("fed") or {}).get("context") or {}
                    save_outlook(db,key,"PASCA_60D",now,context.get("gold"))
            for h,move in event["reaction_seconds"].items():
                if h in ("60","300","900") and at+int(h)<=move["tick"]<=now:
                    db.execute("INSERT OR IGNORE INTO outcomes VALUES(?,?,?,?,?)",(*key,int(h),move["direction"]))
            row=dict(symbol=symbol,kind=kind,utc=utc(at),seen=stamp,bias=event["bias"],
                     history=event.get("history",{}),overlap=len(groups)>1,fresh_tick=report.get("fresh_tick"),
                     details=event.get({"NFP":"nfp","CPI":"cpi","FOMC":"fed","PRESS":"fed"}.get(kind,"")),
                     items=list(items.values()),moves=event["reaction_seconds"])
            if left>0:
                upcoming.append(row)
            else:
                db.execute("INSERT OR REPLACE INTO daily VALUES(?,?,?,?)",(*key,json.dumps(row)))
    return upcoming,notices,active


def record_panel(db,report,now):
    for row in report["upcoming"]+report["released"]:
        result=row["panel"]
        side={"BULLISH":"NAIK","BEARISH":"TURUN"}.get(result["verdict"])
        at=int(datetime.fromisoformat(row["utc"]).timestamp())
        if not side or not 0<=now-row["seen"]<=45:
            continue
        if 300<=at-now<360 and result["phase"]=="PRA":
            phase="PRA_5M"
        elif 0<=now-at<60 and result["phase"]=="PASCA":
            phase="PASCA_60D"
        else:
            continue
        label="PANEL_"+result["mode"]+"_"+phase
        save_outlook(db,(row["symbol"],at,row["kind"]),label,now,side)


def audit(db):
    result=[]
    for symbol,kind,phase,h,n,hits,flat in db.execute("""
        SELECT a.symbol,a.kind,a.phase,b.h,count(*),sum(a.direction=b.side),sum(b.side='NETRAL')
        FROM outlook a JOIN outcomes b USING(symbol,at,kind)
        WHERE a.seen<a.at+b.h GROUP BY a.symbol,a.kind,a.phase,b.h ORDER BY 1,2,3,4"""):
        result.append(dict(symbol=symbol,kind=kind,phase=phase,seconds=h,n=n,hits=hits,
                           opposite=n-hits-flat,flat=flat))
    return result


def summary(db,now,upcoming,health):
    day=utc(now)[:10]
    start=now-now%86400
    released=[]
    for at,raw in db.execute("SELECT at,body FROM daily WHERE at BETWEEN ? AND ? ORDER BY at",(start,now)):
        row=json.loads(raw)
        row["official"]=evidence(db,row["kind"],at,now,{i["code"]:i for i in row["items"]})
        row["assessments"]=[]
        for phase,seen,direction in db.execute("SELECT phase,seen,direction FROM outlook WHERE symbol=? AND at=? AND kind=?",
                                              (row["symbol"],at,row["kind"])):
            results={h:("DATAR" if v["direction"]=="NETRAL" else "SESUAI" if v["direction"]==direction else "BERLAWANAN")
                     for h,v in row["moves"].items() if seen<at+int(h) and v["tick"]<=now}
            row["assessments"].append(dict(phase=phase,seen=seen,direction=direction,results=results))
        released.append(row)
    sources_seen={}
    for kind,checked,error in db.execute("SELECT * FROM health"):
        last=db.execute("SELECT day,known,body FROM official WHERE kind=? AND known<=? ORDER BY known DESC LIMIT 1",
                        (kind,now)).fetchone()
        sources_seen[kind]=dict(checked=checked,error=error,last_known=last[1] if last else None,
                                last_document=json.loads(last[2]) if last else None)
    alerts=[dict(symbol=s,at=utc(t),kind=k,stage=label,seen=utc(v))
            for s,t,k,label,v in db.execute("SELECT * FROM alerts WHERE seen BETWEEN ? AND ? ORDER BY seen",(start,now))]
    return dict(day=day,generated=utc(now),execution=False,observer=health,upcoming=upcoming,
                released=released,alerts=alerts,official=sources_seen,all_time=audit(db))


def write(root,report):
    day=report["day"]
    body=json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)
    page="""<!doctype html><html lang="id"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="15"><title>XAU News</title>
<style>body{background:#121e28;color:#deedf2;max-width:980px;margin:3% auto;padding:1rem;font:16px system-ui}
h1,h2{color:#f6c968}article{border-left:3px solid #48a9a6;padding:.7rem;margin:.6rem 0;background:#1c3040}
pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>XAU News · Riset</h1>"""
    page+=escape(report["generated"]+" · UTC · "+report["observer"])
    for label,k in (("Peringatan hari ini","alerts"),("Akan datang","upcoming"),("Sudah dijadwalkan hari ini","released"),
                    ("Evaluasi seluruh riwayat","all_time")):
        page+="<h2>"+label+"</h2>"
        for r in report[k]:
            short=" · ".join(str(r[v]) for v in ("kind","symbol","stage","utc","at","bias","phase","seconds") if v in r)
            page+="<article>"+escape(short)
            if k=="released":
                page+=" · "+escape((r.get("official") or {}).get("status","TANPA DOKUMEN"))
            if k=="all_time":
                page+=f' · sesuai {r["hits"]}/{r["n"]} · berlawanan {r["opposite"]} · datar {r["flat"]}'
            if "panel" in r:
                result=r["panel"]
                page+="<p><strong>"+escape(result["verdict"])+"</strong> · "+escape(result["mode"])+" · "+escape(result.get("status",result["chief"]["reason"]))+"</p>"
                page+="<details><summary>Bukti dan perbedaan pendapat</summary>"
                page+="<p>Aturan: "+escape(result["chief"]["reason"])+"</p>"
                for label,keys in (("Naik",result["bullish"]),("Turun",result["bearish"])):
                    page+="<p>"+label+" · "+escape(", ".join(keys) or "Belum ada bukti")+"</p>"
                for role,answer in result.get("answers",{}).items():
                    page+="<p><b>"+escape(role+" · "+answer["view"])+"</b> "+escape(answer["reason"])+"</p>"
                page+="<pre>"+escape(json.dumps(result["facts"],indent=2))+"</pre></details>"
            page+="</article>"
        if not report[k]:
            page+="<p>Belum ada data.</p>"
    page+="<details><summary>Data dan status sumber</summary><pre>"+escape(body)+"</pre></details></html>"
    for name,value in ((day+".json",body),("monitor.html",page)):
        tmp=root/(name+".tmp")
        tmp.write_text(value,encoding="utf8")
        tmp.replace(root/name)


def observe_file(db,args,now):
    raw=args.file.read_text(encoding="utf-8-sig")
    def load(path):
        return json.loads(path.read_text(encoding="utf-8-sig")) if path else None
    report=scan(db,raw,now,load(args.inflation_context),load(args.fed_context))
    tmp=ROOT/"monitor-latest.tmp"
    tmp.write_text(json.dumps(report,allow_nan=False),encoding="utf8")
    tmp.replace(ROOT/"latest.json")
    return report


def due(db,kind,last,now,active):
    if now-last>=(120 if kind in active else 1800):
        return True
    # A poll just before release must not postpone the first post-release check.
    return bool(db.execute("SELECT 1 FROM daily WHERE kind=? AND at>? AND at<=? LIMIT 1",
                           (kind,last,now)).fetchone())


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--local-model",help="Optional local Ollama model for six news reviews")
    cli.add_argument("--watch",action="store_true")
    cli.add_argument("--offline",action="store_true")
    cli.add_argument("--file",type=Path)
    cli.add_argument("--fed-context",type=Path)
    cli.add_argument("--inflation-context",type=Path)
    args=cli.parse_args()
    if not args.file and (args.fed_context or args.inflation_context):
        cli.error("Context requires --file")
    root=ROOT/"monitor"
    root.mkdir(parents=True,exist_ok=True)
    jobs={}
    reviews={}
    with ThreadPoolExecutor(max_workers=1) as inference, closing(sqlite3.connect(root/"monitor.sqlite3",timeout=10)) as db, ThreadPoolExecutor(max_workers=4) as pool, closing(sqlite3.connect(ROOT/"news.sqlite3",timeout=10)) as observer:
        setup(db)
        while True:
            now=int(time.time())
            try:
                report=(observe_file(observer,args,now) if args.file else
                        json.loads((ROOT/"latest.json").read_text(encoding="utf8")))
                with db:
                    upcoming,notices,active=process(db,report,now)
                health="OK"
            except (OSError,ValueError,KeyError,TypeError,AttributeError,OverflowError):
                upcoming,notices,active=[],[],set()
                health="KALENDER TIDAK TERSEDIA"
            for notice in notices:
                print("\a"+json.dumps(notice),flush=True)
            if not args.offline:
                checked=dict(db.execute("SELECT kind,checked FROM health"))
                for kind in sources.URLS:
                    if kind not in jobs and due(db,kind,checked.get(kind,0),now,active):
                        jobs[kind]=pool.submit(sources.pull,kind)
                for kind,job in list(jobs.items()):
                    if not args.watch or job.done():
                        if not args.watch:
                            job.exception()
                        with db:
                            capture(db,kind,job,int(time.time()))
                        del jobs[kind]
            current=int(time.time())
            output=summary(db,current,upcoming,health+(" · OFFLINE" if args.offline else ""))
            with db:
                panel.attach(db,output,current,args.local_model,inference,reviews,wait=not args.watch)
                record_panel(db,output,int(time.time()))
            write(root,output)
            if not args.watch:
                print(root/"monitor.html")
                return
            time.sleep(5)


if __name__=="__main__":
    main()
