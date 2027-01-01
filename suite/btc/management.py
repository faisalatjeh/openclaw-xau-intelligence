"""Paired BTCUSD exit research on one shared stream of simulated M5 fills."""
from collections import Counter
from btc import STEP, WARMUP, PROFILES, enter, signal, exit_at, outcome

MODES = ("fixed","breakeven","lock","trailing","partial","early","combined")


def simulate(bars, i, end, original, boundary, mode, slip, fee):
    """i is the entry candle. Decisions at its close apply from the next open."""
    if mode not in MODES:
        raise ValueError("Unknown exit mode")
    p = dict(original)
    d, price = p["direction"], p["price"]
    risk = abs(price-p["sl"])
    remaining, realized = 1.0, 0.0
    pending, stop = None, "SL"
    changes = 0

    def enabled(name):
        return mode in (name,"combined")

    def finish(reason, q):
        net = realized+remaining*outcome(original,q,slip,fee)
        return dict(reason=reason, net_r=net, last=j, partial=remaining<1, adjustments=changes)

    for j in range(i,end):
        b, prev = bars[j], bars[j-1]
        if b.time-prev.time!=STEP or prev.spread<=0:
            return None
        add = prev.spread if d<0 else 0
        first,last = b.open+add,b.close+add
        # Protected orders have priority over discretionary exits at a gap.
        gap = exit_at(p,first,first,first,first,b.time)
        if gap:
            return finish(stop if gap[0]=="SL" else gap[0],gap[1])
        if pending=="PARTIAL":
            realized += .5*outcome(original,first,slip,fee)
            remaining=.5
        elif pending:
            return finish(pending,first)
        pending=None
        hit = exit_at(p,b.low+add,b.high+add,first,last,b.time+STEP)
        if hit:
            return finish(stop if hit[0]=="SL" else hit[0],hit[1])

        if enabled("early"):
            before=bars[j-3:j]
            reverse = (b.close<min(x.low for x in before) if d>0
                       else b.close>max(x.high for x in before))
            if reverse or d*(b.close-boundary)<=0:
                pending="REVERSAL" if reverse else "INVALIDATED"
                continue
        move = d*(last-price)/risk
        if enabled("partial") and remaining==1 and move>=1:
            pending="PARTIAL"
        cover = price+d*(slip+fee)
        candidates=[]
        if enabled("breakeven") and move>=.8:
            candidates.append(("BREAKEVEN",cover))
        if enabled("lock") and move>=1.2:
            candidates.append(("LOCK",cover+d*.4*risk))
        if enabled("trailing") and move>=1:
            avg=sum(x.high-x.low for x in bars[j-13:j+1])/14
            candidates.append(("TRAIL",last-d*max(.5*risk,avg)))
        for name,level in candidates:
            if d*(level-p["sl"])>0 and d*(last-level)>0:
                p["sl"],stop=level,name
                changes+=1
    return None


def paired(bars,start,end,slip,fee,log=None):
    cases=[]
    skipped=0
    i=start
    while i<end-1:
        s=signal(bars,i)
        b=bars[i+1]
        p=enter(s,b.open,bars[i].spread,slip,b.time)
        if not p:
            i+=1
            continue
        length=PROFILES[p["profile"]][0]
        channel=bars[i-length:i]
        boundary=(max(x.high for x in channel) if p["direction"]>0
                  else min(x.low for x in channel))
        row={m:simulate(bars,i+1,end,p,boundary,m,slip,fee) for m in MODES}
        if any(x is None for x in row.values()):
            skipped+=1
            i+=1
            continue
        if log is not None:
            exits = {m:dict(v, exit_bar=bars[v["last"]].time) for m,v in row.items()}
            log.append(dict(opened=b.time, profile=s["profile"], side=s["side"],
                            price=p["price"], sl=p["sl"], tp=p["tp"],
                            spread=bars[i].spread, exits=exits))
        cases.append(row)
        i=max(x["last"] for x in row.values())
    metrics={}
    for m in MODES:
        rows=[c[m] for c in cases]
        total=peak=dd=0
        for r in rows:
            total+=r["net_r"]
            peak=max(total,peak)
            dd=max(dd,peak-total)
        metrics[m]=dict(net_r=round(total,4),closed_drawdown_r=round(dd,4),
                        partials=sum(r["partial"] for r in rows),
                        exits=dict(Counter(r["reason"] for r in rows)))
    for values in metrics.values():
        values["delta_fixed_r"]=round(values["net_r"]-metrics["fixed"]["net_r"],4)
    return dict(cases=len(cases),excluded=skipped,metrics=metrics)


def report(bars,slip,fee):
    if len(bars)<600:
        raise ValueError("Need 600+ bars for management research")
    split=WARMUP+int(.7*(len(bars)-WARMUP))
    train=paired(bars,WARMUP-1,split,slip,fee)
    test=paired(bars,split,len(bars),slip,fee)
    candidate=max(MODES,key=lambda m:train["metrics"][m]["net_r"])
    flags=[]
    if train["cases"]<20 or test["cases"]<10:
        flags.append("small_sample")
    if train["metrics"][candidate]["net_r"]<=0:
        flags.append("training_nonpositive")
    v=test["metrics"][candidate]
    if v["net_r"]<=0 or v["delta_fixed_r"]<=0:
        flags.append("no_positive_holdout_advantage")
    if v["closed_drawdown_r"]>test["metrics"]["fixed"]["closed_drawdown_r"]:
        flags.append("higher_drawdown")
    if any(x.spread<=0 for x in bars) or any(b.time-a.time!=STEP for a,b in zip(bars,bars[1:])):
        flags.append("data_quality")
    return dict(training=train,holdout=test,holdout_from=bars[split].time,
                training_leader=candidate,flags=flags,execution_allowed=False,
                review="WAIT" if flags else "PAPER_REVIEW_ONLY")
