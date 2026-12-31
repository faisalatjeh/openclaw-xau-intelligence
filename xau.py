"""XAUUSD M5 research. Offline replay only. All timestamps are UTC seconds."""
import argparse
import csv
import json
import math
import random
import time
from collections import Counter
from dataclasses import dataclass
from statistics import mean


@dataclass(frozen=True)
class Candle:
    ts: int
    o: float
    h: float
    l: float
    c: float
    spread: float


def synthetic():
    rng=random.Random(1327)
    bars=[]
    start=1736121600
    price=2600
    for day in range(12):
        for k in range(270):
            bias=(.22,0,-.22,0)[(day+k//90)%4]
            end=price+bias+rng.gauss(0,.55)
            bars.append(Candle(start+day*86400+k*300,price,max(end,price)+rng.random()*.4,
                               min(end,price)-rng.random()*.4,end,.12))
            price=end
    return bars


def read(path):
    with open(path,encoding="utf-8-sig",newline="") as f:
        return [Candle(int(r["time"]),*[float(r[k]) for k in ("open","high","low","close","spread")])
                for r in csv.DictReader(f)]


def verify(rows):
    if len(rows)<200:
        raise ValueError("Need at least 200 closed M5 bars")
    last=0
    now=time.time()
    for b in rows:
        if b.ts<=last or b.ts%300 or b.ts+300>now:
            raise ValueError("Duplicate, unordered, unclosed or off-grid timestamp")
        if not (0<b.l<=min(b.o,b.c)<=max(b.o,b.c)<=b.h<math.inf and 0<b.spread<math.inf):
            raise ValueError("Invalid bid OHLC or missing spread")
        last=b.ts


# History length, stop in average ranges, target multiple, holding bars
HORIZONS={"scalp":(9,1.35,1.6,5),"intraday":(32,2.3,2,30),"swing":(120,4,2.6,240)}


def assess(window,spread):
    if len(window)<33:
        return "WARMUP",0,[],0
    last=window[-1]
    width=mean(x.h-x.l for x in window[-25:-1])
    if width<=0 or last.h-last.l>width*2.8 or spread>width*.22:
        return "BLOCKED",0,[],width
    trail=window[-25:]
    path=sum(abs(b.c-a.c) for a,b in zip(trail,trail[1:]))
    slope=(last.c-trail[0].c)/path if path else 0
    state,slots=("TREND",3) if abs(slope)>.52 else ("DRIFT",2) if abs(slope)>.28 else ("RANGE",1)
    ideas=[]
    for name in ("swing","intraday","scalp"):
        n,stop,reward,ttl=HORIZONS[name]
        if len(window)<=n:
            continue
        prior=window[-1-n:-1]
        top=max(x.h for x in prior)
        base=min(x.l for x in prior)
        side=0
        if state=="RANGE" and name=="scalp" and base<last.c<top:
            if last.l<base and last.h<=top and last.c>last.o:
                side=1
            elif last.h>top and last.l>=base and last.c<last.o:
                side=-1
        elif state!="RANGE":
            if last.c>top and slope>0:
                side=1
            elif last.c<base and slope<0:
                side=-1
        if side:
            ideas.append((name,side,width*stop,reward,ttl))
    return state,slots,ideas,width


def size(cash,used,unit_loss,risk,cap):
    if not all(math.isfinite(x) for x in (cash,used,unit_loss,risk,cap)):
        raise ValueError("Non-finite sizing input")
    if not (unit_loss>0 and used>=0 and 0<risk<=cap<=1):
        raise ValueError("Invalid risk parameters")
    budget=max(0,min(cash*risk,cash*cap-used))
    return math.floor(budget/unit_loss*100)/100


def replay(rows,mode="adaptive",cash=10000,risk=.0025,cap=.0075,slip=.04,fee=0,stress=1):
    verify(rows)
    if not (0<cash<math.inf and 0<=slip<math.inf and 0<=fee<math.inf and stress in (1,2)):
        raise ValueError("Invalid starting balance or costs")
    size(cash,0,1,risk,cap)
    if mode not in (*HORIZONS,"adaptive"):
        raise ValueError("Unknown strategy")
    initial=peak=cash
    slip*=stress
    fee*=stress
    book=[]
    ledger=[]
    states=Counter()
    changes=0
    max_count=0
    dd=0
    start=0
    for i,b in enumerate(rows):
        if i==0 or b.ts!=rows[i-1].ts+300:
            start=i
            changes+=int(i>0)
        spread=rows[i-1].spread*stress if i else b.spread*stress
        state,limit,ideas,width=assess(rows[max(start,i-121):i],spread)
        states[state]+=1
        # Reserve original risk for every open trade. Never net opposite directions.
        if i<len(rows)-1 and ideas and len(book)<limit and abs(b.o-rows[i-1].c)<=.35*width:
            for name,d,distance,rr,ttl in ideas:
                if mode not in ("adaptive",name):
                    continue
                if any(p["name"]==name or p["d"]!=d for p in book):
                    continue
                per_lot=(distance+slip)*100+fee
                lots=size(cash,sum(p["reserved"] for p in book),per_lot,risk,cap)
                if not lots or distance<=spread+slip:
                    continue
                fill=b.o+(spread if d>0 else 0)+d*slip
                stop=fill-d*distance
                target=fill+d*distance*rr
                if min(stop,target)<=0:
                    continue
                book.append(dict(name=name,d=d,lots=lots,entry=fill,sl=stop,tp=target,
                                 reserved=lots*per_lot,opened=b.ts,expiry=b.ts+ttl*300))
                break
        max_count=max(max_count,len(book))
        for p in book[:]:
            d=p["d"]
            add=spread if d<0 else 0
            opening=b.o+add
            adverse=(b.l if d>0 else b.h)+add
            favorable=(b.h if d>0 else b.l)+add
            if d*(opening-p["sl"])<=0:
                why,q="STOP_GAP",opening
            elif d*(opening-p["tp"])>=0:
                why,q="TARGET",p["tp"]
            elif b.ts>=p["expiry"]:
                why,q="TIME",opening
            elif d*(adverse-p["sl"])<=0:
                why,q="STOP",p["sl"]
            elif d*(favorable-p["tp"])>=0:
                why,q="TARGET",p["tp"]
            elif b.ts+300>=p["expiry"] or i==len(rows)-1:
                why,q=("TIME" if b.ts+300>=p["expiry"] else "END"),b.c+add
            else:
                continue
            pnl=((d*(q-p["entry"])-slip)*100-fee)*p["lots"]
            cash+=pnl
            peak=max(cash,peak)
            dd=max(dd,peak-cash)
            ledger.append(dict(p,exit_bar=b.ts,reason=why,net_usd=round(pnl,4)))
            book.remove(p)
    return dict(mode=mode,trades=len(ledger),net_usd=round(cash-initial,2),
                closed_drawdown_usd=round(dd,2),max_positions=max_count,
                breaks=changes,states=states,ledger=ledger)


def compare(rows,**params):
    verify(rows)
    cut=int(len(rows)*.7)
    if len(rows)-cut<200:
        raise ValueError("Comparison needs at least 667 bars")
    out={}
    for mode in (*HORIZONS,"adaptive"):
        out[mode]={}
        for key,data,mult in (("early",rows[:cut],1),("later",rows[cut:],1),("later_double_cost",rows[cut:],2)):
            result=replay(data,mode,stress=mult,**params)
            del result["ledger"]
            out[mode][key]=result
    return out


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    src=cli.add_mutually_exclusive_group(required=True)
    src.add_argument("--example",action="store_true")
    src.add_argument("--csv")
    cli.add_argument("--cash",type=float,default=10000)
    cli.add_argument("--risk",type=float,default=.0025)
    cli.add_argument("--cap",type=float,default=.0075)
    cli.add_argument("--slip",type=float,default=.04)
    cli.add_argument("--fee",type=float,default=0)
    cli.add_argument("--ledger",action="store_true")
    a=vars(cli.parse_args())
    try:
        path=a.pop("csv")
        demo=a.pop("example")
        rows=synthetic() if demo else read(path)
        run=replay if a.pop("ledger") else compare
        print(json.dumps(dict(source="SYNTHETIC" if demo else "CSV_UNVERIFIED",
                              execution=False,parameters=a,results=run(rows,**a)),allow_nan=False,indent=2))
    except (ValueError,KeyError,OSError,TypeError,csv.Error,OverflowError) as err:
        cli.error(str(err))
