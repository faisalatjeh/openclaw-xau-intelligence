"""Directional research hypotheses and single-position M1 simulation. No account access."""
from bisect import bisect_right, bisect_left
from collections import Counter
from macro import has_missing
from statistics import mean
from intelligence import PERIODS, closed, describe, summarize

# trigger, context, pending lifetime and maximum holding time (minutes)
PROFILES={"scalp":("M1","M5",5,30),"intraday":("M5","H1",30,360),
          "swing":("M15","H4",120,2880)}


def evaluate(frames,name,d,bid,spread,stamp,cost):
    trigger,context,lifetime,hold=PROFILES[name]
    f=frames[trigger]
    side,direction,opposite=("BUY","UP","DOWN") if d==1 else ("SELL","DOWN","UP")
    sweep="LOW" if d==1 else "HIGH"
    evidence=[]
    objections=[]
    if frames[context]["bias"]==direction:
        evidence.append("context")
    if f["bias"]==direction:
        evidence.append("structure")
    if f["efficiency"]*d>.18:
        evidence.append("momentum")
    if f["regime"]=="TREND_"+direction:
        evidence.append("trend")
    if f["event"].endswith("_"+direction):
        evidence.append("break")
    if sweep in f["sweep"]:
        evidence.append("rejection")
    if f["event"].endswith("_"+opposite):
        objections.append("opposing_break")
    if any(frames[k]["bias"]!=direction for k in ("H1","H4","D1")):
        objections.append("higher_bias")
    if "context" not in evidence or len(evidence)<3:
        objections.append("weak_setup")
    support=f["pivot_low"] if d>0 else f["pivot_high"]
    if support is None:
        support=f["range_low"] if d>0 else f["range_high"]
    zone=f["zones"].get("demand" if d==1 else "supply")
    ask_offset=spread if d>0 else 0
    quote=bid+ask_offset
    if "break" in evidence or "rejection" in evidence:
        kind,price="MARKET",quote
    elif zone and d*(bid-(zone["high"]+zone["low"])/2)>spread:
        kind,price="LIMIT",(zone["high"]+zone["low"])/2+ask_offset
    else:
        edge=f["range_high"] if d>0 else f["range_low"]
        kind,price="STOP",edge+ask_offset+d*spread
    stop=support-d*spread+(spread if d<0 else 0)
    distance=d*(price-stop)
    if distance<=2*spread or min(stop,price)<=0:
        objections.append("invalid_stop")
    if kind=="STOP" and d*(price-quote)<=0:
        objections.append("passed_trigger")
    # Cap reward at the nearest unbroken structural level in higher frames.
    barriers=[]
    for key in PERIODS:
        if PERIODS[key]<=PERIODS[trigger]:
            continue
        level=frames[key]["range_high" if d>0 else "range_low"]+(spread if d<0 else 0)
        if d*(level-price)>0:
            barriers.append(d*(level-price))
    reward=min([2*distance]+barriers)
    target=price+d*reward
    ratio=(reward-cost)/(distance+cost) if distance>0 else 0
    if ratio<1.25 or target<=0:
        objections.append("limited_room")
    return dict(profile=name,side=side,points=len(evidence),evidence=evidence,
                blockers=objections,kind=kind,price=price,sl=stop,tp=target,
                net_rr=round(ratio,3),created=stamp,expires=stamp+(1 if kind=="MARKET" else lifetime)*60,
                hold_seconds=hold*60,spread=spread)


def decide(report,bar,cost=.10):
    frames=report["frames"]
    flags=list(report["flags"])
    candidates=[]
    if bar and all(f["status"]=="OK" for f in frames.values()):
        if bar.ts+60!=report["asof_utc"]//60*60:
            flags.append("stale_reference")
        for name in PROFILES:
            for d in (1,-1):
                c=evaluate(frames,name,d,bar.c,bar.spread,report["asof_utc"],cost)
                bias=report.get("macro",{}).get("bias","NEUTRAL")
                if bias not in ("NEUTRAL",c["side"]):
                    c["blockers"].append("macro_conflict")
                candidates.append(c)
    else:
        flags.append("incomplete_frames")
    return dict(execution=False,blockers=flags,candidates=candidates,
                **choose(candidates,flags,"adaptive"))


def choose(cases,flags,mode):
    viable=[p for p in cases if not p["blockers"] and mode in ("adaptive",p["profile"])]
    if flags or not viable:
        return dict(side="WAIT",plan=None,reason="market_filter" if flags else "no_valid_setup")
    selected=max(viable,key=lambda p:(p["points"],p["net_rr"]))
    return dict(side=selected["side"],plan=selected,reason="paper_candidate")


class History:
    def __init__(self,data,cutoff):
        self.rows={}
        self.closes={}
        self.cache={}
        for key,sec in PERIODS.items():
            rows=[b for b in data.get(key,[]) if b.ts+sec<=cutoff]
            closed(rows,sec,cutoff)
            if len(rows)<32:
                raise ValueError("At least 32 closed bars required for "+key)
            self.rows[key]=rows
            self.closes[key]=[b.ts+sec for b in rows]

    def at(self,stamp):
        frames={}
        for key,sec in PERIODS.items():
            n=bisect_right(self.closes[key],stamp)
            token=(n, bool(n and stamp-self.closes[key][n-1]>=sec))
            if key not in self.cache or self.cache[key][0]!=token:
                self.cache[key]=(token,describe(self.rows[key][max(0,n-100):n],sec,stamp))
            frames[key]=self.cache[key][1]
        return summarize(frames,stamp)


def process(plan,bar,spread,cost):
    """Update a copy in place. Return an outcome and net R when resolved."""
    d=1 if plan["side"]=="BUY" else -1
    intrabar=False
    if "fill" not in plan:
        if bar.ts>=plan["expires"]:
            return "EXPIRED",None
        entry_spread=spread if d>0 else 0
        first=bar.o+entry_spread
        base=plan["price"]
        if spread>plan["spread"]*2 or d*(bar.o+(spread if d<0 else 0)-plan["sl"])<=0:
            return "INVALID",None
        kind=plan["kind"]
        if kind=="MARKET":
            price=first
        else:
            sign=d if kind=="STOP" else -d
            touched=sign*((bar.h if sign>0 else bar.l)+entry_spread-base)>=0
            stop_hit=d*((bar.l if d>0 else bar.h+spread)-plan["sl"])<=0
            if not touched:
                return ("INVALID",None) if stop_hit else None
            intrabar=sign*(first-base)<0
            price=first if kind=="STOP" and not intrabar else base
        risk=d*(price-plan["sl"])
        if (risk<=spread or d*(plan["tp"]-price)-cost<1.25*(risk+cost)
                or abs(price-base)>.2*abs(base-plan["sl"])):
            return "PRICE_REJECT",None
        plan.update(fill=price,risk=risk,until=bar.ts+plan["hold_seconds"])
    offset=spread if d<0 else 0
    opening=bar.o+offset
    low,high=bar.l+offset,bar.h+offset
    if d*(opening-plan["sl"])<=0 and not intrabar:
        reason,price="GAP_SL",opening
    elif d*(opening-plan["tp"])>=0 and not intrabar:
        reason,price="TP",plan["tp"]
    elif d*((low if d>0 else high)-plan["sl"])<=0:
        reason,price="SL",plan["sl"]
    elif not intrabar and d*((high if d>0 else low)-plan["tp"])>=0:
        reason,price="TP",plan["tp"]
    elif bar.ts+60>=plan["until"]:
        reason,price="TIME",bar.c+offset
    else:
        return None
    return reason,(d*(price-plan["fill"])-cost)/plan["risk"]


def boundaries(history):
    minutes=history.rows["M1"]
    warm_until=max(times[31] for times in history.closes.values())
    begin=bisect_left(history.closes["M1"],warm_until+60)
    split=begin+int(.7*(len(minutes)-begin))
    if len(minutes)-split<100:
        raise ValueError("Need at least 334 M1 bars after the 32-bar warmup on all frames")
    return begin,split


def compare(data,cutoff,cost,overlay=None):
    history=History(data,cutoff)
    minutes=history.rows["M1"]
    modes=(*PROFILES,"adaptive")
    results={}
    begin,split=boundaries(history)
    for phase,start,end in (("early",begin,split),("later",split,len(minutes))):
        stats={m:dict(events=Counter(),trades=0,net_r=0.,peak=0.,drawdown_r=0.) for m in modes}
        active={}
        checks=0
        flags=Counter()
        missing=0
        for j in range(start,end):
            bar=minutes[j]
            prev=minutes[j-1]
            if bar.ts!=prev.ts+60:
                for m in active:
                    stats[m]["events"]["UNRESOLVED_GAP"]+=1
                active.clear()
                continue
            if overlay:
                for m,p in list(active.items()):
                    if overlay.cancel(p,bar.ts):
                        stats[m]["events"]["MACRO_CANCEL"]+=1
                        del active[m]
            if bar.ts%300==0:
                checks+=1
                market=history.at(bar.ts)
                r=decide(overlay.apply(market) if overlay else market,prev,cost)
                flags.update(r["blockers"])
                missing+=int(has_missing(r["blockers"]))
                for m in modes:
                    if m in active and "fill" not in active[m]:
                        plan=active[m]
                        reasons=r["blockers"]
                        if bar.ts>=plan["expires"] or reasons or any(
                            c["side"]==plan["side"] and c["profile"]==plan["profile"]
                            and c["blockers"] for c in r["candidates"]):
                            stats[m]["events"]["EXPIRED" if bar.ts>=plan["expires"] else "CANCEL"]+=1
                            del active[m]
                    if m not in active:
                        p=choose(r["candidates"],r["blockers"],m)["plan"]
                        if p:
                            active[m]=p.copy()
            for m,p in list(active.items()):
                outcome=process(p,bar,prev.spread,cost)
                if outcome:
                    why,net=outcome
                    s=stats[m]
                    s["events"][why]+=1
                    if net is not None:
                        s["trades"]+=1
                        s["net_r"]+=net
                        s["peak"]=max(s["peak"],s["net_r"])
                        s["drawdown_r"]=max(s["drawdown_r"],s["peak"]-s["net_r"])
                    del active[m]
        for m,s in stats.items():
            if m in active:
                s["events"]["UNRESOLVED_END"]+=1
            del s["peak"]
            for key in ("net_r","drawdown_r"):
                s[key]=round(s[key],4)
            s["incomplete"]=any(k.startswith("UNRESOLVED") for k in s["events"])
        results[phase]=dict(checks=checks,flags=flags,modes=stats,macro_missing_checks=missing if overlay else None)
    return dict(start_utc=minutes[begin].ts,split_utc=minutes[split].ts,execution=False,**results)
