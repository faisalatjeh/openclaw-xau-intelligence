"""Historical NFP evidence only. Never writes to the live observer's database."""
import argparse
import csv
import json
import math
from collections import Counter
from datetime import date,datetime,timezone
from pathlib import Path
from statistics import mean,median
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError

HERE=Path(__file__).resolve().parent
HORIZONS=(60,300,900)


def table(path):
    with path.open(encoding="utf-8-sig",newline="") as src:
        yield from csv.DictReader(src,delimiter="\t")


def releases(root=HERE):
    try:
        eastern=ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:
        eastern=None
    data={}
    for r in table(root/"nfp.tsv"):
        dt=datetime.strptime(r["utc"],"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        # Windows without tzdata can still replay the fixed, already converted archive.
        local=dt.astimezone(eastern) if eastern else dt
        times=("08:30:00",) if eastern else ("12:30:00","13:30:00")
        period=r["period"]
        if (period in data or local.strftime("%H:%M:%S") not in times or
                not r["archive"].endswith(local.strftime("empsit_%m%d%Y.htm"))):
            raise ValueError("Invalid release "+period)
        data[period]=dict(period=period,utc=r["utc"],at=int(dt.timestamp()),
                          first_k=int(r["first_k"]),archive=r["archive"])
    for p in table(root/"previews.tsv"):
        row=data[p["period"]]
        day=date.fromisoformat(p["publication_date"])
        if ("preview" in row or day>=datetime.fromtimestamp(row["at"],timezone.utc).date() or
                not p["source"].startswith("https://")):
            raise ValueError("Duplicate or late preview")
        row["preview"]=dict(day=day.isoformat(),forecast_k=int(p["forecast_k"]),source=p["source"])
    rows=sorted(data.values(),key=lambda r:r["at"])
    if len(set(r["at"] for r in rows))!=len(rows):
        raise ValueError("Duplicate timestamps")
    return rows


def ticks_file(path,symbol,events):
    # Stream an ordered file, retaining only the event windows.
    from bisect import bisect_right
    stamps=[r["at"]*1000 for r in events]
    groups={t:[] for t in stamps}
    last=0
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        if not {"symbol","time_msc","bid","ask"}<=set(reader.fieldnames or []):
            raise ValueError("Expected symbol,time_msc,bid,ask")
        for r in reader:
            if r["symbol"]!=symbol:
                continue
            t=int(r["time_msc"])
            if t<last:
                raise ValueError("Ticks out of order")
            last=t
            idx=bisect_right(stamps,t+30000)-1
            if idx>=0 and t<=stamps[idx]+915000:
                groups[stamps[idx]].append((t,float(r["bid"]),float(r["ask"])))
    return lambda at:groups[at*1000]


def terminal_ticks(api,symbol,at):
    start=datetime.fromtimestamp(at-30,timezone.utc)
    end=datetime.fromtimestamp(at+916,timezone.utc)
    ticks=api.copy_ticks_range(symbol,start,end,api.COPY_TICKS_ALL)
    if ticks is None:
        return None
    return [(int(r["time_msc"]),float(r["bid"]),float(r["ask"])) for r in ticks]


def reaction(at,ticks):
    if ticks is None:
        return dict(status="MT5_ERROR",moves={})
    base=None
    moves={}
    last=0
    for ts,bid,ask in ticks:
        if ts<last:
            raise ValueError("Ticks out of order")
        last=ts
        if not 0<bid<ask<math.inf:
            continue
        delta=ts-at*1000
        if -30000<=delta<0:
            base=(ts,bid,ask)
        if not base:
            continue
        for h in HORIZONS:
            key=str(h)
            if h*1000<=delta<=(h+15)*1000 and key not in moves:
                _,b,a=base
                change=round(((bid+ask)-(b+a))/2,8)
                spread=round(max(a-b,ask-bid),8)
                side="NETRAL" if abs(change)<=spread else "NAIK" if change>0 else "TURUN"
                moves[key]=dict(direction=side,usd_oz=change,tick_ms=ts,spread_threshold=spread)
    status="NO_BASE" if not base else "COMPLETE" if len(moves)==3 else "INCOMPLETE"
    return dict(status=status,base=base,moves=moves)


def errors(values):
    return dict(n=len(values),mae_k=round(mean(map(abs,values)),3) if values else None)


def ar1(past):
    """Expanding linear autoregression of first releases, fitted only on past pairs."""
    x,y=past[:-1],past[1:]
    mx,my=mean(x),mean(y)
    variance=sum((v-mx)**2 for v in x)
    slope=sum((a-mx)*(b-my) for a,b in zip(x,y))/variance if variance else 0
    return my+slope*(past[-1]-mx)


def analyze(rows,fetch=None):
    observations=[]
    rolling=[]
    learned=[]
    same_period=[]
    paired=[]
    previews=[]
    output=[]
    coverage=Counter()
    scores={str(h):dict(n=0,aligned=0,flat=0) for h in HORIZONS}
    for event in rows:
        r=dict(event)
        actual=r["first_k"]
        if len(observations)>=3:
            baseline=median(observations[-3:])
            r["previous_three_median_k"]=baseline
            rolling.append(actual-baseline)
        if len(observations)>=12:
            estimate=ar1(observations)
            r["ar1_k"]=round(estimate,3)
            learned.append(actual-estimate)
            same_period.append(actual-baseline)
        observations.append(actual)
        price=reaction(r["at"],fetch(r["at"])) if fetch else dict(status="NO_PRICE_SOURCE",moves={})
        r["xau"]=price
        coverage[price["status"]]+=1
        if "preview" in r:
            surprise=actual-r["preview"]["forecast_k"]
            r["surprise_k"]=surprise
            if "previous_three_median_k" in r:
                paired.append(actual-r["previous_three_median_k"])
                previews.append(surprise)
            if surprise:
                hypothesis="TURUN" if surprise>0 else "NAIK"
                r["conditional_gold"]=hypothesis
                for key,m in price["moves"].items():
                    scores[key]["n"]+=1
                    scores[key]["aligned"]+=int(m["direction"]==hypothesis)
                    scores[key]["flat"]+=int(m["direction"]=="NETRAL")
        output.append(r)
    return dict(execution=False,releases=len(rows),previous_three=errors(rolling),
                walk_forward=dict(ar1=errors(learned),previous_three=errors(same_period)),
                paired=dict(previous_three=errors(paired),published_preview=errors(previews)),
                coverage=dict(coverage),conditional_alignment_seconds=scores,events=output)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    sources=cli.add_mutually_exclusive_group()
    sources.add_argument("--ticks",type=Path)
    sources.add_argument("--mt5",action="store_true")
    cli.add_argument("--symbol",default="XAUUSD")
    cli.add_argument("--details",action="store_true")
    args=cli.parse_args()
    if not args.symbol.startswith("XAUUSD") or "247" in args.symbol:
        cli.error("Regular XAUUSD only")
    rows=releases()
    if args.mt5:
        import MetaTrader5 as mt5
        if not mt5.initialize():
            cli.error("MT5 unavailable")
        try:
            if not mt5.symbol_info(args.symbol):
                cli.error("Unknown MT5 symbol")
            result=analyze(rows,lambda at:terminal_ticks(mt5,args.symbol,at))
        finally:
            mt5.shutdown()
    else:
        result=analyze(rows,ticks_file(args.ticks,args.symbol,rows) if args.ticks else None)
    result["symbol"]=args.symbol
    if not args.details:
        result.pop("events")
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
