"""Standalone XAU news observer. No broker API, network or trade commands."""
import argparse
import labor
import fed as fomc
import inflation
import json
import math
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path.home()/".xau-news"
# Sign of the hypothesized gold response to a POSITIVE surprise.
SIGNS={"cpi-yy":-1,"core-cpi-yy":-1,"core-pce-price-index-yy":-1,"pce-price-index-yy":-1,
       "nonfarm-payrolls":-1,"unemployment-rate":1,"average-hourly-earnings-mm":-1,
       "cpi-mm":-1,"core-cpi-mm":-1,"pce-price-index-mm":-1,
       "core-pce-price-index-mm":-1,"initial-jobless-claims":1,
       "retail-sales-mm":-1,"ism-manufacturing-pmi":-1,"ism-non-manufacturing-pmi":-1}
HORIZONS=(60,300,900)


def number(s):
    if not s:
        return None
    n=float(s)
    if not math.isfinite(n):
        raise ValueError("Non-finite number")
    return n


def parse(text,now):
    header,*lines=text.strip().splitlines()
    stamp,symbol,tick,bid,ask=header.split(";")
    stamp,tick=int(stamp),int(tick)
    bid,ask=number(bid),number(ask)
    if not symbol.startswith("XAUUSD") or "247" in symbol or not 0<=now-stamp<=45:
        raise ValueError("Wrong symbol or stale calendar")
    price=(bid,ask) if bid and ask and 0<bid<ask and 0<=stamp-tick<=10 else None
    groups={}
    context=[]
    for line in lines:
        at,code,f,p,a,r,high=line.split(";")
        at=int(at)
        code=inflation.ALIASES.get(code.lower(),code.lower())
        if high=="H":
            if (code in labor.LEADS or code in inflation.LEADS) and at<stamp:
                context.append((at,code,dict(actual=number(a),previous=number(p))))
            continue
        if code not in SIGNS and code not in labor.LEADS and code not in inflation.LEADS and high!="1" and not code.startswith(("fed-","fomc-")):
            continue
        if not code.replace("-","").replace("_","").isalnum():
            raise ValueError("Invalid event code")
        batch=groups.setdefault(at,{})
        if code in batch:
            raise ValueError("Ambiguous release")
        batch[code]=dict(forecast=number(f),previous=number(p),actual=number(a),revision=number(r))
    return stamp,symbol,tick,price,groups,context


def direction(value):
    return "NAIK" if value>0 else "TURUN" if value<0 else "NETRAL"


def evaluate(batch,released):
    votes=set()
    missing=False
    fed=False
    details=[]
    for code,row in sorted(batch.items()):
        f,p=row["forecast"],row["previous"]
        a,r=(row["actual"],row["revision"]) if released else (None,None)
        sign=SIGNS.get(code)
        fed|=code.startswith(("fed-","fomc-"))
        item=dict(code=code,forecast=f,previous=p,actual=a,revision=r)
        if sign and f is not None:
            item.update(above=direction(sign),below=direction(-sign))
            if a is not None:
                delta=round(a-f,8)
                item.update(surprise=delta,pressure=direction(delta*sign))
                if delta:
                    votes.add(item["pressure"])
                if code=="nonfarm-payrolls" and r is not None and p is not None and r!=p:
                    item["revision_pressure"]=direction((r-p)*sign)
                    votes.add(item["revision_pressure"])
            else:
                missing=True
        else:
            missing=True
        details.append(item)
    if fed:
        bias="FOMC_REVIEW"
    elif not released:
        bias="SKENARIO"
    elif missing:
        bias="DATA_TIDAK_LENGKAP"
    elif len(votes)>1:
        bias="CAMPURAN"
    else:
        bias=next(iter(votes),"NETRAL")
    return bias,details


def empirical(counts):
    # Only label a historical skew when the Wilson lower bound is above 50%.
    n=sum(counts.values())
    if n<30:
        return "SAMPEL_KURANG"
    z=1.96
    for side in ("NAIK","TURUN"):
        p=counts.get(side,0)/n
        lower=(p+z*z/(2*n)-z*math.sqrt((p*(1-p)+z*z/(4*n))/n))/(1+z*z/n)
        if lower>.5:
            return side
    return "TIDAK_JELAS"


def distribution(db,symbol,pattern,at):
    out={}
    for horizon in HORIZONS:
        rows=db.execute("""SELECT outcome,count(*) FROM labels WHERE symbol=? AND pattern=?
            AND horizon=? AND observed<? GROUP BY outcome""",(symbol,pattern,horizon,at))
        counts=dict(rows)
        n=sum(counts.values())
        out[str(horizon//60)+"m"]=dict(n=n,counts=counts,historical_skew=empirical(counts))
    return out


def scan(db,text,now,extra=None,fed_context=None):
    stamp,symbol,tick,price,groups,context=parse(text,now)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS events(symbol TEXT,at INTEGER,state TEXT,PRIMARY KEY(symbol,at));
    CREATE TABLE IF NOT EXISTS labels(symbol TEXT,at INTEGER,pattern TEXT,horizon INTEGER,
      observed INTEGER,outcome TEXT,PRIMARY KEY(symbol,at,pattern,horizon));
    """)
    labor.setup(db)
    inflation.setup(db)
    reports=[]
    with db:
        db.execute("BEGIN IMMEDIATE")
        for at,code,row in context:
            labor.remember(db,symbol,at,stamp,code,row)
            inflation.remember(db,symbol,at,stamp,code,row)
        for at,batch in sorted(groups.items()):
            for code,row in batch.items():
                labor.remember(db,symbol,at,stamp,code,row)
                inflation.remember(db,symbol,at,stamp,code,row)
            old=db.execute("SELECT state FROM events WHERE symbol=? AND at=?",(symbol,at)).fetchone()
            state=json.loads(old[0]) if old else dict(locked={},actual={},moves={})
            if stamp<state.get("stamp",0):
                raise ValueError("Out-of-order snapshot")
            state["stamp"]=stamp
            age=stamp-at
            if age<0:
                if any(row["actual"] is not None for row in batch.values()):
                    state["early"]=True
                if not state.get("early"):
                    state["locked"]={k:dict(v,actual=None,revision=None) for k,v in batch.items()}
                    state["known"]=stamp
                    if price and tick<at:
                        state["base"]=[tick,*price]
            else:
                for code,row in batch.items():
                    if row["actual"] is not None:
                        state["actual"].setdefault(code,[row["actual"],row["revision"],stamp])
            cpi=inflation.observe(db,symbol,at,stamp,now,batch,state,extra)
            nfp=None
            if labor.NFP in batch:
                nfp=labor.observe(db,symbol,at,stamp,batch[labor.NFP],state.get("early",False),now)
            locked=state["locked"]
            view={}
            for code in set(batch)|set(locked):
                a,r,received=state["actual"].get(code,[None,None,None])
                view[code]=dict(locked.get(code,dict(forecast=None,previous=None)),actual=a,revision=r)
            bias,items=evaluate(view,age>=0)
            if state.get("early") or (age>=0 and (not locked or at-state["known"]>90)):
                bias="TANPA_SNAPSHOT_VALID"
            elif age>=0 and set(locked)!=set(batch):
                bias="KALENDER_BERUBAH"
            base=state.get("base")
            valid=base and 0<at-base[0]<=30
            pre="|".join(sorted(view))
            patterns=[pre]
            if all(v["forecast"] is not None and v["previous"] is not None for v in view.values()):
                changes=[direction(view[k]["forecast"]-view[k]["previous"]) for k in sorted(view)]
                patterns.append(pre+":forecast_vs_previous:"+",".join(changes))
            if bias in ("NAIK","TURUN","CAMPURAN","NETRAL"):
                patterns.append(pre+":"+bias)
            history={pattern:distribution(db,symbol,pattern,at) for pattern in patterns}
            if valid and price and locked and not state.get("early") and at-state["known"]<=90 and set(locked)==set(batch):
                for h in HORIZONS:
                    if h<=tick-at<=h+15 and h<=age<=h+15 and str(h) not in state["moves"]:
                        _,bid,ask=base
                        change=sum(price)/2-(bid+ask)/2
                        reaction=direction(change) if abs(change)>max(ask-bid,price[1]-price[0]) else "NETRAL"
                        state["moves"][str(h)]=dict(usd_oz=round(change,5),direction=reaction,tick=tick)
                        for pattern in patterns:
                            if pattern!=pre and ":forecast_vs_previous:" not in pattern and any(v[2]>=at+h for v in state["actual"].values()):
                                continue
                            db.execute("INSERT OR IGNORE INTO labels VALUES(?,?,?,?,?,?)",
                                       (symbol,at,pattern,h,stamp,reaction))
            db.execute("INSERT OR REPLACE INTO events VALUES(?,?,?)",(symbol,at,json.dumps(state)))
            moves=state["moves"]
            alignment="BELUM_ADA_KONFIRMASI"
            if moves and bias in ("NAIK","TURUN"):
                latest=moves[max(moves,key=int)]["direction"]
                alignment="SEARAH" if latest==bias else "DATAR" if latest=="NETRAL" else "BERLAWANAN"
            policy=fomc.observe(set(batch),at,stamp,state,moves,fed_context)
            reports.append(dict(fed=policy,cpi=cpi,nfp=nfp,alignment=alignment,utc=datetime.fromtimestamp(at,timezone.utc).isoformat(),seconds_to_release=at-stamp,
                bias=bias,items=items,forecast_locked_at=state.get("known"),base_valid=bool(valid),
                reaction_seconds=state["moves"],history=history))
    return dict(symbol=symbol,asof=stamp,execution=False,fresh_tick=bool(price),events=reports)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--file",type=Path)
    mode.add_argument("--cpi-audit",action="store_true")
    parser.add_argument("--fed-context",type=Path)
    parser.add_argument("--inflation-context",type=Path)
    mode.add_argument("--nfp-audit",action="store_true")
    mode.add_argument("--latest",action="store_true")
    parser.add_argument("--watch",action="store_true")
    args=parser.parse_args()
    if args.cpi_audit:
        print(json.dumps(inflation.evaluate(),indent=2))
        return
    if args.latest:
        try:
            report=json.loads((ROOT/"latest.json").read_text(encoding="utf8"))
            if not 0<=int(time.time())-report["asof"]<=45:
                raise ValueError("Stale snapshot")
        except (OSError,ValueError,KeyError,TypeError):
            report=dict(execution=False,status="TIDAK_TERSEDIA")
        print(json.dumps(report,indent=2))
        return
    ROOT.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(ROOT/"news.sqlite3")) as db:
        if args.nfp_audit:
            labor.setup(db)
            print(json.dumps(dict(execution=False,nfp=labor.audit(db)),indent=2))
            return
        while True:
            try:
                raw=args.file.read_text(encoding="utf-8-sig")
                extra=json.loads(args.inflation_context.read_text(encoding="utf-8-sig")) if args.inflation_context else None
                context=json.loads(args.fed_context.read_text(encoding="utf-8-sig")) if args.fed_context else None
                report=scan(db,raw,int(time.time()),extra,context)
            except (ValueError,OSError,OverflowError,KeyError,TypeError,AttributeError) as exc:
                report=dict(execution=False,status="TIDAK_TERSEDIA",reason=str(exc))
            output=json.dumps(report,ensure_ascii=True,indent=2)
            tmp=ROOT/"latest.tmp"
            tmp.write_text(output,encoding="utf8")
            tmp.replace(ROOT/"latest.json")
            print(output,flush=True)
            if not args.watch:
                return
            time.sleep(5)


if __name__=="__main__":
    main()
