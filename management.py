"""Paired M1 exit experiments plus an independent, capped simulation book."""
from collections import Counter
from macro import has_missing
from decision import History, PROFILES, boundaries, decide, process

MODES=("fixed","breakeven","lock","partial","structure","target","reversal","combined")
BUDGET=25.0
CAP=75.0


def direction(p):
    return 1 if p["side"]=="BUY" else -1


def cancelled(p,review,stamp):
    if "fill" in p:
        return False
    if stamp>=p["expires"]:
        return True
    if review is None:
        return False
    return bool(review["blockers"]) or not any(
        c["side"]==p["side"] and c["profile"]==p["profile"] and not c["blockers"]
        for c in review["candidates"])


def step(p,mode,bar,previous,frame,cost):
    """Only the open and already closed bars can inform discretionary actions."""
    if mode not in MODES:
        raise ValueError("Unknown exit mode")
    if bar.ts!=previous.ts+60:
        raise ValueError("Noncontiguous M1")
    if "fill" not in p or mode=="fixed":
        return process(p,bar,previous.spread,cost)
    d=direction(p)
    offset=previous.spread if d<0 else 0
    first=bar.o+offset
    mark=previous.c+offset
    risk=p["risk"]
    move=d*(mark-p["fill"])/risk

    def enabled(name):
        return mode==name or mode=="combined"

    def net(price):
        return (d*(price-p["fill"])-cost)/risk

    def settle(why,r):
        return why,p.get("realized",0)+p.get("remaining",1)*r

    # Existing protective levels win over amendments at a gap.
    if d*(first-p["sl"])<=0 or d*(first-p["tp"])>=0:
        return settle(*process(p,bar,previous.spread,cost))
    f=frame if frame and frame["status"]=="OK" else {}
    against="DOWN" if d>0 else "UP"
    if enabled("reversal") and f.get("event") in ("CHOCH_"+against,"BOS_"+against):
        return settle("REVERSAL",net(first))
    if enabled("partial") and move>=1 and "remaining" not in p and net(first)>0:
        p.update(remaining=.5,realized=.5*net(first))
    stops=[]
    if enabled("breakeven") and move>=.8:
        stops.append(("BREAKEVEN",p["fill"]+d*cost))
    if enabled("lock") and move>=1.25:
        stops.append(("LOCK",p["fill"]+d*(.5*risk+cost)))
    if enabled("structure") and move>=.5 and f:
        pivot=f["pivot_low" if d>0 else "pivot_high"]
        if pivot is not None:
            stops.append(("STRUCTURE",pivot+offset-d*previous.spread))
    for label,level in stops:
        if level>0 and d*(level-p["sl"])>0 and d*(first-level)>previous.spread:
            p.update(sl=level,stop_label=label)
    # A single extension on a confirmed continuation. No repeated target chasing.
    if (enabled("target") and move>=1 and not p.get("extended") and
            f.get("event")==("BOS_UP" if d>0 else "BOS_DOWN")):
        level=p["tp"]+d*.5*risk
        if level>0:
            p.update(tp=level,extended=True)
    result=process(p,bar,previous.spread,cost)
    if result:
        why,r=result
        if why=="SL":
            why=p.get("stop_label",why)
        return settle(why,r)


def stats(values):
    total=peak=dd=0.
    for value in values:
        total+=value
        peak=max(peak,total)
        dd=max(dd,peak-total)
    return dict(n=len(values),net=round(total,5),closed_dd=round(dd,5),
                average=round(total/len(values),5) if values else None)


def supports_add(existing,idea,prev,cost):
    for p in existing:
        if "fill" not in p or p["side"]!=idea["side"]:
            return False
        mark=prev.c+(prev.spread if direction(p)<0 else 0)
        if direction(p)*(mark-p["fill"])-cost<.5*p["risk"]:
            return False
    return True


def reserve(book,idea,prev,regime,cost):
    """Allocate continuous USD exposure. Never assume a broker lot size."""
    if not idea or idea["blockers"] or idea["profile"] in book:
        return None
    if len(book)>=3 or sum(p["budget"] for p in book.values())+BUDGET>CAP:
        return None
    if book:
        if regime!="TREND_"+("UP" if direction(idea)>0 else "DOWN"):
            return None
        if not supports_add(book.values(),idea,prev,cost):
            return None
    # Size before fill using the largest admissible drift, plus costs.
    worst=1.2*abs(idea["price"]-idea["sl"])+cost
    if worst>0:
        return dict(idea,budget=BUDGET,ounces=BUDGET/worst,addition=bool(book))


def phase(history,start,end,cost,overlay=None,log=None):
    rows=history.rows["M1"]
    case=None
    variants={}
    resolved={}
    pairs=[]
    exclusions=Counter()
    book={}
    dollars=[]
    events=Counter()
    peak_slots=peak_budget=0
    checks=0
    macro_blocks=Counter()
    for j in range(start,end):
        bar,prev=rows[j],rows[j-1]
        if bar.ts!=prev.ts+60:
            if variants:
                exclusions["gap"]+=1
                if log is not None:
                    case["state"]="GAP"
            if book:
                events["unresolved_gap"]+=len(book)
            variants.clear()
            resolved.clear()
            book.clear()
            continue
        market=review=None
        if bar.ts%300==0:
            checks+=1
            market=history.at(bar.ts)
            if overlay:
                market=overlay.apply(market)
                macro_blocks.update(market["macro"]["flags"])
            review=decide(market,prev,cost)
            if log is not None:
                from council import digest
                record=dict(at=bar.ts,side=review["side"],flags=review["blockers"],
                            session="+".join(k for k,v in market["sessions"].items() if v["active"]) or "OFF",
                            state="WAIT" if not review["plan"] else "BUSY",plan=review["plan"],
                            evidence=digest(dict(market,decision=review,cost_per_oz=cost)))
                log.append(record)
        if overlay:
            if variants and overlay.cancel(next(iter(variants.values())),bar.ts):
                exclusions["macro_cancel"]+=1
                if log is not None:
                    case["state"]="MACRO_CANCEL"
                variants.clear()
                resolved.clear()
            for name,p in list(book.items()):
                if overlay.cancel(p,bar.ts):
                    events["macro_cancel"]+=1
                    del book[name]
        if variants and cancelled(next(iter(variants.values())),review,bar.ts):
            exclusions["cancel_or_expire"]+=1
            if log is not None:
                case["state"]="CANCEL_OR_EXPIRE"
            variants.clear()
            resolved.clear()
        for name,p in list(book.items()):
            invalid_add=False
            if "fill" not in p and p["addition"]:
                others=[q for q in book.values() if q is not p]
                invalid_add=(not others or not supports_add(others,p,prev,cost) or
                             (market is not None and market["frames"]["M5"].get("regime")!=
                              ("TREND_UP" if direction(p)>0 else "TREND_DOWN")))
            if invalid_add or cancelled(p,review,bar.ts):
                events["cancel_or_expire"]+=1
                del book[name]
        if review and review["plan"]:
            if not variants:
                variants={k:review["plan"].copy() for k in MODES}
                if log is not None:
                    case=record
                    case["state"]="UNRESOLVED"
            ranked=sorted(review["candidates"],key=lambda x:(x["points"],x["net_rr"]),reverse=True)
            for idea in ranked:
                new=reserve(book,idea,prev,market["frames"]["M5"].get("regime"),cost)
                if new:
                    events["add_plan" if book else "first_plan"]+=1
                    book[new["profile"]]=new
                    break
        peak_slots=max(peak_slots,len(book))
        peak_budget=max(peak_budget,sum(p["budget"] for p in book.values()))

        def context(p):
            frame=PROFILES[p["profile"]][0]
            if market and market["frames"][frame].get("end")==bar.ts:
                return market["frames"][frame]
            return None

        for mode,p in list(variants.items()):
            outcome=step(p,mode,bar,prev,context(p),cost)
            if log is not None and mode=="fixed" and "fill" in p:
                case.setdefault("filled",bar.ts)
                case["fill_price"]=p["fill"]
            if outcome:
                why,r=outcome
                if r is None:
                    exclusions[why]+=1
                    if log is not None:
                        case["state"]=why
                    variants.clear()
                    resolved.clear()
                    break
                resolved[mode]=(why,r,"remaining" in p,p.get("extended",False))
                if log is not None:
                    case.setdefault("exits",{})[mode]=dict(reason=why,net_r=r,exit_bar=bar.ts)
                del variants[mode]
        if len(resolved)==len(MODES):
            if log is not None:
                case["state"]="MATCHED"
            pairs.append(resolved)
            resolved={}
        for name,p in list(book.items()):
            outcome=step(p,"combined",bar,prev,context(p),cost)
            if outcome:
                why,r=outcome
                events[why]+=1
                if r is not None:
                    dollars.append(p["ounces"]*r*p["risk"])
                del book[name]
    if variants:
        exclusions["end"]+=1
    if book:
        events["unresolved_end"]+=len(book)
    scores={}
    for mode in MODES:
        scores[mode]=dict(stats([row[mode][1] for row in pairs]),
                          exits=Counter(row[mode][0] for row in pairs),
                          partials=sum(row[mode][2] for row in pairs),
                          extensions=sum(row[mode][3] for row in pairs))
    return dict(checks=checks,macro_blocks=macro_blocks,matched=len(pairs),excluded=exclusions,exits_r=scores,
                portfolio_usd=dict(stats(dollars),events=events,peak_slots=peak_slots,
                                   peak_reserved=peak_budget,incomplete=any(
                                       k.startswith("unresolved") for k in events)))


def study(data,cutoff,cost,overlay=None,logs=None):
    history=History(data,cutoff)
    start,split=boundaries(history)
    rows=history.rows["M1"]
    early=phase(history,start,split,cost,overlay,None if logs is None else logs["early"])
    later=phase(history,split,len(rows),cost,overlay,None if logs is None else logs["later"])
    flags=[]
    for key,report in (("early",early),("later",later)):
        if has_missing(report["macro_blocks"]):
            flags.append(key+"_macro_incomplete")
        if report["portfolio_usd"]["incomplete"]:
            flags.append(key+"_incomplete_portfolio")
        if report["matched"]<(30 if key=="early" else 15):
            flags.append(key+"_small_sample")
        if report["excluded"]["gap"] or report["excluded"]["end"]:
            flags.append(key+"_incomplete_pairs")
    return dict(execution=False,split_utc=rows[split].ts,early=early,later=later,
                flags=flags,status="HOLD" if flags else "RESEARCH_ONLY")
