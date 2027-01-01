"""Paired, non-overlapping M5 entry experiments. No broker actions."""
from collections import Counter
from btc import STEP, signal, exit_at
from market import analyze

KINDS = ("MARKET", "LIMIT", "STOP")
TTL = {"scalp":2, "intraday":4, "swing":12}
MIN_RR = 1.2


def plans(s, b, slip, fee):
    d = 1 if s["side"]=="BUY" else -1
    risk = s["distance"]
    quote = b.close + (b.spread if d==1 else 0)
    result = {}
    for kind,offset in zip(KINDS,(0,-.35,.25)):
        level = quote+d*risk*offset
        start = b.time+STEP
        count = 1 if kind=="MARKET" else TTL[s["profile"]]
        plan = dict(kind=kind,direction=d,level=level,sl=level-d*risk,
                    tp=level+d*risk*s["reward_r"],start=start,until=start+STEP*count,
                    invalid_bid=b.close-d*.8*risk,max_spread=s["max_spread"],
                    drift=min(.1*risk,s["max_drift"]),hold=s["hold_bars"],
                    slip=slip,fee=fee)
        plan["zone"] = ([level-plan["drift"],level+plan["drift"]]
                        if kind=="MARKET" else [level,level])
        plan["net_rr"] = rr(plan,level)
        result[kind]=plan
    return result


def rr(p, price):
    d = p["direction"]
    costs = p["fee"]+p["slip"]*(1 if p["kind"]=="LIMIT" else 2)
    loss = d*(price-p["sl"])+costs
    return (d*(p["tp"]-price)-costs)/loss if loss>0 else -1


def simulate(p, bars, i, end, detail=None):
    d,k = p["direction"],p["kind"]
    if min(p["sl"],p["tp"])<=0 or p["net_rr"]<MIN_RR:
        return "RR_BLOCK",0,i
    pos = None
    for j in range(i+1,end):
        b,spread = bars[j],bars[j-1].spread
        if b.time != bars[j-1].time+STEP or spread<=0:
            return "DATA_GAP",0,j
        intrabar = False
        if pos is None:
            if b.time>=p["until"]:
                return "EXPIRED",0,j-1
            if spread>p["max_spread"] or d*(b.open-p["invalid_bid"])<=0:
                return "CANCEL",0,j
            add = spread if d==1 else 0
            first = b.open+add
            price = p["level"]
            if k=="MARKET":
                if abs(first-price)>p["drift"]:
                    return "CANCEL",0,j
                price = first
            else:
                sign = d if k=="STOP" else -d
                extreme = (b.high if sign==1 else b.low)+add
                if sign*(extreme-price)<0:
                    if d*(b.close-p["invalid_bid"])<=0:
                        return "CANCEL",0,j
                    if b.time+STEP>=p["until"]:
                        return "EXPIRED",0,j
                    continue
                intrabar = sign*(first-price)<0
                if not intrabar and k=="STOP":
                    price=first
            if rr(p,price)<MIN_RR or (k=="STOP" and abs(price-p["level"])>p["drift"]):
                return "RR_BLOCK",0,j
            fill = price+(0 if k=="LIMIT" else d*p["slip"])
            pos = dict(p,expires=b.time+p["hold"]*STEP)
            if detail is not None:
                detail.update(opened=b.time,fill=fill,expires=pos["expires"])
        add = spread if d==-1 else 0
        hit = exit_at(pos,b.low+add,b.high+add,b.open+add,b.close+add,b.time+STEP)
        # An intrabar trigger cannot claim a favorable earlier touch.
        if intrabar and hit and hit[0]=="TP":
            hit = None
        if hit:
            reason,q = hit
            if intrabar and reason=="SL":
                q = p["sl"]
            if detail is not None:
                detail.update(exit_quote=q,exit_bar=b.time)
            pnl = (q-fill)*d-p["slip"]-p["fee"]
            return reason,pnl/abs(p["level"]-p["sl"]),j
    return "INCOMPLETE",0,end-1


def candidate(bars,i,slip,fee):
    s = signal(bars,i)
    if s["side"]=="WAIT":
        return None
    market = analyze(bars[max(0,i-1439):i+1],bars[i].time+STEP)
    if market["quality"]["grade"]!="ALIGNED_FOR_REVIEW":
        return None
    return s["profile"],plans(s,bars[i],slip,fee)


def compare(bars,start,end,slip,fee):
    groups = {}
    skipped = 0
    i=start
    while i<end-1:
        c=candidate(bars,i,slip,fee)
        if not c:
            i+=1
            continue
        name,options=c
        outcomes={k:simulate(p,bars,i,end) for k,p in options.items()}
        i=max(i+1,max(x[2] for x in outcomes.values()))
        if any(v[0] in ("DATA_GAP","INCOMPLETE") for v in outcomes.values()):
            skipped+=1
            continue
        groups.setdefault(name,[]).append(outcomes)
    stats={}
    for name,rows in groups.items():
        stats[name]={}
        for k in KINDS:
            counts=Counter(r[k][0] for r in rows)
            net=sum(r[k][1] for r in rows)
            stats[name][k]=dict(events=dict(counts),cases=len(rows),
                fills=sum(counts[x] for x in ("TP","SL","TIME")),
                mean_r_per_case=round(net/len(rows),5),net_r=round(net,4))
    return dict(profiles=stats,excluded_pairs=skipped)


def select(scores):
    valid=[k for k,v in scores.items() if v["fills"]>=20 and v["mean_r_per_case"]>0]
    return max(valid,key=lambda k:scores[k]["mean_r_per_case"],default="WAIT")


def report(bars,slip,fee):
    if len(bars)<2000:
        raise ValueError("Entry analysis needs 2000+ completed M5 candles")
    split=1440+int((len(bars)-1441)*.7)
    train=compare(bars,1439,split,slip,fee)
    test=compare(bars,split,len(bars)-1,slip,fee)
    picks={name:select(scores) for name,scores in train["profiles"].items()}
    c=candidate(bars,len(bars)-1,slip,fee)
    out=dict(training=train,holdout=test,holdout_from=bars[split].time,
             training_choices=picks,execution_allowed=False,review="WAIT")
    if not c:
        return dict(out,reason="no_aligned_breakout")
    profile,options=c
    pick=picks.get(profile,"WAIT")
    out.update(profile=profile,alternatives=options)
    if pick=="WAIT":
        return dict(out,reason="insufficient_training_evidence")
    score=test["profiles"].get(profile,{}).get(pick)
    if not score or score["fills"]<10 or score["net_r"]<=0:
        return dict(out,reason="holdout_not_confirmed")
    if options[pick]["net_rr"]<MIN_RR or min(options[pick]["tp"],options[pick]["sl"])<=0:
        return dict(out,reason="invalid_levels_or_rr")
    return dict(out,review=pick,reason="historical_research_only")
