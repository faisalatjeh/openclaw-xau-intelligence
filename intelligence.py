"""Closed-bar XAUUSD diagnostics using native timeframes. No order interface."""
import argparse
import json
import math
import random
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from xau import Candle, read

PERIODS = dict(M1=60,M5=300,M15=900,H1=3600,H4=14400,D1=86400)
SESSIONS = {"Tokyo":("Asia/Tokyo",9,18),"London":("Europe/London",8,17),
            "New_York":("America/New_York",8,17)}


def sessions(ts):
    result={}
    for name,(tz,start,end) in SESSIONS.items():
        local=datetime.fromtimestamp(ts,timezone.utc).astimezone(ZoneInfo(tz))
        result[name]=dict(local=local.isoformat(),active=local.weekday()<5 and start<=local.hour<end)
    return result


def closed(rows,step,cutoff):
    selected=[]
    for b in rows:
        if b.ts+step>cutoff:
            continue
        if (b.ts<=0 or b.ts%60 or (selected and b.ts-selected[-1].ts<step)
                or not 0<b.l<=min(b.o,b.c)<=max(b.o,b.c)<=b.h<math.inf
                or not 0<b.spread<math.inf):
            raise ValueError("Invalid closed native bar at "+str(b.ts))
        selected.append(b)
    return selected[-100:]


def structure(rows):
    # Center pivots require two closed bars on the right before the event bar.
    highs, lows=[],[]
    for i in range(2,len(rows)-3):
        others=rows[i-2:i]+rows[i+1:i+3]
        if rows[i].h>max(x.h for x in others):
            highs.append(rows[i].h)
        if rows[i].l<min(x.l for x in others):
            lows.append(rows[i].l)
    bias="MIXED"
    if len(highs)>=2 and len(lows)>=2:
        if highs[-1]>highs[-2] and lows[-1]>lows[-2]:
            bias="UP"
        elif highs[-1]<highs[-2] and lows[-1]<lows[-2]:
            bias="DOWN"
    last=rows[-1]
    prev=rows[-2]
    high=highs[-1] if highs else None
    low=lows[-1] if lows else None
    direction=None
    if high and prev.c<=high<last.c:
        direction="UP"
    elif low and prev.c>=low>last.c:
        direction="DOWN"
    event="NONE"
    if direction:
        event=("BREAK" if bias=="MIXED" else "BOS" if bias==direction else "CHOCH")+"_"+direction
    past=rows[-21:-1]
    ceiling=max(x.h for x in past)
    floor=min(x.l for x in past)
    sweep=[]
    if floor<=last.c<=ceiling:
        if last.h>ceiling:
            sweep.append("HIGH")
        if last.l<floor:
            sweep.append("LOW")
    return dict(bias=bias,event=event,pivot_high=high,pivot_low=low,
                range_high=ceiling,range_low=floor,sweep=sweep)


def zones(rows,step):
    found={}
    floor,ceiling=math.inf,-math.inf
    for i in range(len(rows)-1,11,-1):
        a,b,c=rows[i-2:i+1]
        if i+1<len(rows):
            floor=min(floor,rows[i+1].l)
            ceiling=max(ceiling,rows[i+1].h)
        if c.ts-a.ts!=2*step:
            continue
        def add(name,lo,hi):
            if hi>lo and name not in found:
                found[name]=dict(low=lo,high=hi,confirmed_at=c.ts+step)
        if c.l>a.h and floor>a.h:
            add("bull_fvg",a.h,min(c.l,floor))
        if c.h<a.l and ceiling<a.l:
            add("bear_fvg",max(c.h,ceiling),a.l)
        if c.l<=a.h and c.h>=a.l:
            continue
        width=mean(x.h-x.l for x in rows[i-11:i-1])
        if abs(b.c-b.o)>1.5*width:
            if a.c<a.o and b.c>a.h and c.l>a.h and floor>a.l:
                add("demand",a.l,a.o)
            if a.c>a.o and b.c<a.l and c.h<a.l and ceiling<a.h:
                add("supply",a.o,a.h)
    return found


def describe(rows,step,cutoff):
    bars=closed(rows,step,cutoff)
    if not bars:
        return dict(status="MISSING")
    end=bars[-1].ts+step
    gaps=[i for i in range(1,len(bars)) if bars[i].ts-bars[i-1].ts!=step]
    meta=dict(end=end,breaks=len(gaps),count=len(bars))
    if len(bars)>=32 and len(gaps)>len(bars)//3:
        return dict(meta,status="CHECK_INTERVAL")
    if cutoff-end>=step:
        return dict(meta,status="STALE")
    if len(bars)<32 or (gaps and len(bars)-gaps[-1]<3):
        return dict(meta,status="WARMUP")
    ranges=[b.h-b.l for b in bars]
    base=mean(ranges[-29:-1])
    if base<=0:
        return dict(meta,status="FLAT")
    walk=sum(abs(a.c-b.c) for a,b in zip(bars[-21:-1],bars[-20:]))
    efficiency=(bars[-1].c-bars[-21].c)/walk if walk else 0
    ratio=mean(ranges[-6:])/base
    if ranges[-1]>3*base or ratio>1.8:
        regime="SHOCK"
    elif abs(efficiency)>.42:
        regime="TREND_UP" if efficiency>0 else "TREND_DOWN"
    elif abs(efficiency)<.2:
        regime="RANGE"
    else:
        regime="TRANSITION"
    return dict(meta,status="OK",regime=regime,efficiency=round(efficiency,4),
                range_ratio=round(ratio,4),spread_ratio=bars[-1].spread/base,
                zones=zones(bars,step),**structure(bars))


def analyze(data,cutoff):
    frames={k:describe(data.get(k,[]),v,cutoff) for k,v in PERIODS.items()}
    return summarize(frames,cutoff)


def summarize(frames,cutoff):
    flags=[]
    warnings=[]
    for name,f in frames.items():
        if f["status"]!="OK":
            flags.append(name+"_"+f["status"])
        else:
            if f["regime"]=="SHOCK":
                flags.append(name+"_SHOCK")
            if len(f["sweep"])==2:
                flags.append(name+"_AMBIGUOUS")
            if name in ("M1","M5") and f["spread_ratio"]>.25:
                flags.append(name+"_SPREAD")
            if f["breaks"]:
                warnings.append(name+"_CHECK_GAPS")
    bias={frames[k].get("bias") for k in ("D1","H4","H1")}
    if len(bias)!=1 or not bias.issubset({"UP","DOWN"}):
        flags.append("UNCLEAR_HIGHER_FRAMES")
    return dict(asof_utc=cutoff,execution=False,sessions=sessions(cutoff),frames=frames,
                status="WAIT" if flags else "RESEARCH_ONLY",flags=flags,warnings=warnings)


def example(history=False):
    rng=random.Random(71)
    start=1736121600
    price=2700
    minutes=[]
    for i in range(40*1440):
        close=price+rng.gauss(0,.22)
        minutes.append(Candle(start+i*60,price,max(price,close)+.07,min(price,close)-.07,close,.06))
        price=close
    result={}
    for name,seconds in PERIODS.items():
        n=seconds//60
        result[name]=[]
        start_index=0 if history else max(0,len(minutes)-100*n)
        for j in range(start_index,len(minutes),n):
            bars=minutes[j:j+n]
            result[name].append(Candle(bars[0].ts,bars[0].o,max(b.h for b in bars),
                                       min(b.l for b in bars),bars[-1].c,.06))
    return result,start+len(minutes)*60


def terminal(api,symbol):
    from export_mt5 import collect
    first=api.account_info()
    now=int(time.time())
    if not first or not api.terminal_info().connected:
        raise ValueError("Terminal disconnected")
    data={name:collect(api,symbol,100,name) for name in PERIODS}
    final=api.account_info()
    if not final or (final.login,final.server)!=(first.login,first.server) or not api.terminal_info().connected:
        raise ValueError("Terminal changed during snapshot")
    if int(time.time())//60!=now//60:
        raise ValueError("Minute changed during snapshot, repeat")
    return data,now


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    group=cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--example",action="store_true")
    group.add_argument("--folder",type=Path)
    group.add_argument("--mt5")
    news=cli.add_mutually_exclusive_group()
    news.add_argument("--macro",type=Path,help="Local point-in-time JSON")
    news.add_argument("--example-macro",action="store_true",help="Synthetic releases and quotes with --example")
    cli.add_argument("--asof",type=int)
    actions=cli.add_mutually_exclusive_group()
    actions.add_argument("--council",action="store_true",help="Prepare or verify a two-round OpenClaw review")
    cli.add_argument("--reviews",type=Path)
    cli.add_argument("--challenges",type=Path)
    actions.add_argument("--decision",action="store_true")
    actions.add_argument("--learn",action="store_true",help="Journal a paired historical study and review exit performance")
    cli.add_argument("--journal",action="store_true",help="Save decision or council output in a local journal")
    actions.add_argument("--manage",action="store_true",help="Compare matched exits and a separate adaptive book")
    actions.add_argument("--compare",action="store_true")
    cli.add_argument("--cost",type=float,default=.10,help="Round trip USD/oz excluding spread")
    a=cli.parse_args()
    try:
        if a.journal and not (a.decision or a.council):
            cli.error("--journal requires --decision or --council")
        if (a.reviews or a.challenges) and not a.council:
            cli.error("Review files require --council")
        if a.challenges and not a.reviews:
            cli.error("--challenges requires --reviews")
        if not 0<=a.cost<math.inf:
            cli.error("Invalid round-trip cost")
        if (a.compare or a.manage or a.learn) and a.mt5:
            cli.error("Use --folder or --example for historical comparison")
        if a.folder:
            if not a.asof or not 0<a.asof<=time.time():
                cli.error("--folder requires historical --asof UTC seconds")
            data={k:read(a.folder/(k+".csv")) for k in PERIODS if (a.folder/(k+".csv")).is_file()}
            stamp,source=a.asof,"HISTORICAL_CSV"
        elif a.asof is not None:
            cli.error("--asof requires --folder")
        elif a.example:
            data,stamp=example(a.compare or a.manage or a.learn)
            source="SYNTHETIC"
        else:
            import MetaTrader5 as api
            if not api.initialize():
                cli.error("MT5 unavailable")
            try:
                data,stamp=terminal(api,a.mt5)
            finally:
                api.shutdown()
            source="MT5_"+a.mt5
            if a.council:
                stamp-=stamp%60
        from macro import load, sample
        if a.example_macro and not a.example:
            cli.error("--example-macro requires --example")
        if a.macro and a.example:
            cli.error("Do not mix external data with synthetic prices")
        overlay=sample(stamp) if a.example_macro else load(a.macro) if a.macro else None
        if a.learn:
            from learning import learn
            output=learn(data,stamp,a.cost,overlay,source)
        elif a.manage:
            from management import study
            output=study(data,stamp,a.cost,overlay)
        elif a.compare:
            from decision import compare
            output=compare(data,stamp,a.cost,overlay)
        else:
            output=analyze(data,stamp)
            if overlay:
                output=overlay.apply(output)
            if a.decision or a.council:
                from decision import decide
                latest=closed(data.get("M1",[]),60,stamp)
                output["decision"]=decide(output,latest[-1] if latest else None,a.cost)
        if a.council or a.decision or a.compare or a.manage:
            output["cost_per_oz"]=a.cost
        output["macro_source"]="SYNTHETIC" if a.example_macro else "USER_FILE" if a.macro else "OFF"
        if a.council:
            from council import read_rows, review
            output["council"]=review(output,source,read_rows(a.reviews) if a.reviews else None,
                                     read_rows(a.challenges) if a.challenges else None)
        if a.journal:
            from learning import remember
            output["journal"]=remember(output,source)
        print(json.dumps(dict(output,source=source),allow_nan=False,indent=2))
    except ZoneInfoNotFoundError:
        cli.error("Install timezone data with python -m pip install tzdata")
    except (sqlite3.Error,ValueError,KeyError,TypeError,AttributeError,ImportError,OSError,OverflowError) as err:
        cli.error(str(err))
