"""Time-gated FOMC evidence. Uses local data only. No execution interface."""
import argparse
import csv
import json
import math
import re
import time
from datetime import datetime,timezone
from pathlib import Path
from statistics import median

HERE=Path(__file__).resolve().parent
DECISIONS={"fed-interest-rate-decision","fomc-statement","fomc-economic-projections"}
PRESS="fomc-press-conference"
# Illustrative phrase markers. A missing marker is never an opposite signal.
CUES={
    "slower_cuts":(1,r"slower pace of (?:rate )?cuts|slow the pace of further adjustments"),
    "caution_easing":(1,r"more cautious as we consider further (?:cuts|adjustments)"),
    "inflation_risk":(1,r"upside risks to inflation (?:have |has )?(?:risen|increased)|inflation remains elevated"),
    "possible_hikes":(1,r"additional (?:policy firming|rate increases)|further tightening (?:is|may be) appropriate"),
    "employment_risk":(-1,r"downside risks to employment (?:have |has )?(?:risen|increased)"),
    "disinflation":(-1,r"greater confidence that inflation is moving sustainably|inflation has eased substantially"),
    "faster_cuts":(-1,r"faster pace of (?:rate )?cuts|accelerate the pace of (?:rate )?cuts"),
    "timing_change":(0,r"extent and timing of additional adjustments")
}


def number(v):
    if type(v) not in (int,float) or not math.isfinite(v) or not -5<=v<=30:
        raise ValueError("Invalid percentage")
    return v


def timestamp(t):
    if type(t) is not int or t<=0:
        raise ValueError("Expected positive Unix UTC seconds")
    return t


def stance(value):
    return "HAWKISH" if value>0 else "DOVISH" if value<0 else "NETRAL"


def combine(views):
    signs=set(views)-{"NETRAL","BELUM_ADA"}
    return "CAMPURAN" if len(signs)>1 else next(iter(signs),"BELUM_ADA")


def language(text):
    if not isinstance(text,str) or len(text)>120000:
        raise ValueError("Expected plain text")
    found={}
    for sentence in re.split(r"[.!?;\n]+",text.lower()):
        if re.search(r"\b(if|unless|not|never|would|could|might|hypothetical)\b|n['’]t\b",sentence):
            continue
        for key,(sign,expression) in CUES.items():
            if re.search(r"\b(?:"+expression+r")\b"," ".join(sentence.split())):
                found[key]=sign
    return found


def changes(old,new):
    previous,current=language(old),language(new)
    added=sorted(current.keys()-previous.keys())
    return dict(added=added,removed=sorted(previous.keys()-current.keys()),
                unchanged=sorted(current.keys()&previous.keys()),
                tone=combine(stance(current[k]) for k in added))


def archive():
    out={}
    with (HERE/"dots.tsv").open(encoding="utf8") as src:
        for r in csv.DictReader(src,delimiter="\t"):
            year=r["year"]
            values=out.setdefault(r["meeting"],{}).setdefault(year,[])
            values.extend([number(float(r["midpoint_pct"]))]*int(r["count"]))
    return out


def compare(old,new):
    result={}
    for year in sorted(old.keys()&new.keys()):
        a,b=old[year],new[year]
        if not re.fullmatch(r"20[0-9]{2}",year) or not all(isinstance(v,list) and 1<=len(v)<=25 for v in (a,b)):
            raise ValueError("Invalid dot year or participant count")
        for v in a+b:
            number(v)
        delta=round(100*(median(b)-median(a)),4)
        result[year]=dict(before=median(a),after=median(b),change_bp=delta,
                          n_before=len(a),n_after=len(b),low=min(b),high=max(b),tone=stance(delta))
    return result


def projections(date):
    data=archive()
    if date not in data:
        raise ValueError("No archived SEP for that date")
    prior=max((d for d in data if d<date),default=None)
    url="https://www.federalreserve.gov/monetarypolicy/fomcprojtabl{}.htm"
    return dict(previous=prior,meeting=date,source=url.format(date),previous_source=url.format(prior) if prior else None,
                years=compare(data.get(prior,{}),data[date]))


def path(moves):
    first=moves.get("60",{}).get("direction")
    if first not in ("NAIK","TURUN"):
        return "AWAL_TIDAK_JELAS"
    later=[moves[h]["direction"] for h in ("300","900") if h in moves]
    if not later:
        return "TUNGGU"
    if any(v not in ("NETRAL",first) for v in later):
        return "BERBALIK_LALU_KEMBALI" if later[-1]==first else "BERBALIK"
    return "MEREDA" if later[-1]=="NETRAL" else "SEARAH"


def rate(actual,previous,expected):
    result=dict(actual_pct=number(actual))
    if previous is not None:
        result["change_bp"]=round((actual-number(previous))*100,4)
    if expected is not None:
        result["surprise_bp"]=round((actual-number(expected))*100,4)
        result["tone"]=stance(result["surprise_bp"])
    return result


def analyze(data,asof):
    release=timestamp(data["release_utc"])
    asof=timestamp(asof)
    report=dict(execution=False,asof=asof,release_utc=release,phase="PRA_RILIS",
                gold="TUNGGU",evidence={},tone="BELUM_ADA")
    if data.get("historical_demo"):
        report["note"]="DEMO: illustrative transcript availability times, selected excerpts only"
    forecast=data.get("expectation")
    expected=None
    if forecast and timestamp(forecast["known"])<=asof and forecast["known"]<release:
        expected=number(forecast["upper"])
        report["expected_upper_pct"]=expected
    if asof<release:
        report["scenarios"]={"above":"TEKANAN_TURUN","below":"TEKANAN_NAIK","match":"TUNGGU_PANDUAN"}
        return report
    report["phase"]="KEPUTUSAN"
    evidence=report["evidence"]
    views=[]
    def available(key,start):
        item=data.get(key)
        if item is None:
            return None
        known=timestamp(item["known"])
        if known<start:
            raise ValueError("Premature "+key)
        return item if known<=asof else None
    decision=available("decision",release)
    if decision:
        item=rate(decision["upper"],decision.get("previous_upper"),expected)
        evidence["decision"]=item
        views.append(item.get("tone","BELUM_ADA"))
    statement=available("statement",release)
    if statement:
        item=changes(statement["previous"],statement["current"])
        evidence["statement"]=item
        views.append(item["tone"])
    dots=available("dots",release)
    if dots:
        date=datetime.fromtimestamp(release,timezone.utc)
        years=(projections(date.strftime("%Y%m%d"))["years"] if dots.get("archive") is True
               else compare(dots["previous"],dots["current"]))
        evidence["dots"]=years
        views.append(years.get(str(date.year+1),{}).get("tone","BELUM_ADA"))
    if "press_utc" in data:
        press=timestamp(data["press_utc"])
        if press<=release:
            raise ValueError("Conference must follow decision")
        if asof>=press:
            report["phase"]="KONFERENSI"
            chair=[]
            for stage in ("opening","qa"):
                item=available(stage,press)
                if item:
                    result=changes("",item["chair_text"])
                    evidence[stage]=result
                    chair.append(result["tone"])
            views.append(combine(chair))
    report["tone"]=combine(views)
    if report["tone"]=="CAMPURAN":
        report["gold"]="CAMPURAN"
    elif len([v for v in views if v in ("HAWKISH","DOVISH")])>=2:
        report["gold"]={"HAWKISH":"TEKANAN_TURUN","DOVISH":"TEKANAN_NAIK"}[report["tone"]]
    return report


def observe(codes,at,stamp,state,moves,extra):
    press=PRESS in codes
    if not press and not DECISIONS.intersection(codes):
        return None
    result=dict(stage="KONFERENSI" if press else "KEPUTUSAN",
                price_path=path(moves),execution=False)
    key="fed-interest-rate-decision"
    locked=state["locked"].get(key)
    if locked and not state.get("early") and (stamp<at or at-state["known"]<=90):
        result["calendar_forecast"]=locked["forecast"]
        if key in state["actual"] and stamp>=at:
            result["calendar_rate"]=rate(state["actual"][key][0],locked["previous"],locked["forecast"])
    if extra and not extra.get("historical_demo") and extra.get("press_utc" if press else "release_utc")==at:
        # Do not attribute subsequent conference information to the decision window.
        limit=stamp if press else min(stamp,extra.get("press_utc",stamp+1)-1)
        result["context"]=analyze(extra,limit)
        decision=result["context"]["evidence"].get("decision")
        if decision and "calendar_rate" in result and decision["actual_pct"]!=result["calendar_rate"]["actual_pct"]:
            result["context"].update(gold="TUNGGU",warning="RATE_MISMATCH")
    return result


def replay(data,asof,file,symbol):
    from history import ticks_file,reaction
    events=[("decision",data["release_utc"])]
    if "press_utc" in data:
        events.append(("conference",data["press_utc"]))
    if not symbol.startswith("XAUUSD") or "247" in symbol:
        raise ValueError("Regular XAUUSD only")
    if len(events)>1 and events[1][1]-events[0][1]<946:
        raise ValueError("Overlapping price windows")
    fetch=ticks_file(file,symbol,[dict(at=t) for _,t in events])
    out={}
    for name,at in events:
        if at<=asof:
            result=reaction(at,[tick for tick in fetch(at) if tick[0]<=asof*1000])
            result["path"]=path(result["moves"])
            out[name]=result
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    src=parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--dots",metavar="YYYYMMDD")
    src.add_argument("--file",type=Path)
    parser.add_argument("--asof",type=int)
    parser.add_argument("--ticks",type=Path)
    parser.add_argument("--symbol",default="XAUUSD")
    args=parser.parse_args()
    if args.dots:
        if args.asof is not None or args.ticks:
            parser.error("--dots is retrospective. Use --file for timed analysis.")
        report=projections(args.dots)
    else:
        now=int(time.time())
        if args.asof is not None and args.asof>now:
            parser.error("Future cutoff")
        data=json.loads(args.file.read_text(encoding="utf-8-sig"))
        report=analyze(data,now if args.asof is None else args.asof)
        if args.ticks:
            report["price"]=replay(data,report["asof"],args.ticks,args.symbol)
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
