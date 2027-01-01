"""Rolling training and strictly later evaluation of unchanged BTC profiles."""
from dataclasses import replace
from btc import PROFILES, STEP, WARMUP, check, replay

MODES = (*PROFILES, "adaptive")


def pick(scores):
    eligible = [m for m in MODES if scores[m]["trades"] >= 20 and scores[m]["net_r"] > 0]
    return max(eligible, key=lambda m: scores[m]["net_r"] - scores[m]["closed_drawdown_r"],
               default="WAIT")


def validate(bars, slip, fee, folds=3):
    check(bars)
    if not 2 <= folds <= 10:
        raise ValueError("Use 2 to 10 folds.")
    size = (len(bars)-WARMUP)//(folds+2)
    if size < 300:
        raise ValueError(f"Need at least {WARMUP+300*(folds+2)} M5 candles.")
    # Approximate opening spread with last completed bar. Never condition entry
    # on the spread summarized over the bar being traded.
    priced = [bars[0]] + [replace(b,spread=a.spread) for a,b in zip(bars,bars[1:])]
    stressed = [replace(b,spread=2*b.spread) for b in priced]
    windows = []
    for k in range(folds):
        mid = len(bars)-(folds-k)*size
        start, end = mid-2*size, mid+size
        train = {m:replay(priced,m,start,mid,slip,fee) for m in MODES}
        selected = pick(train)
        normal = {m:replay(priced,m,mid,end,slip,fee) for m in MODES}
        stress = {m:replay(stressed,m,mid,end,2*slip,2*fee) for m in MODES}
        windows.append(dict(train_from=bars[start].time, test_from=bars[mid].time,
                            test_until_exclusive=bars[end-1].time+STEP,
                            selected=selected, training=train, test=normal, stress=stress))

    def summary(mode):
        pairs = [(w, w["selected"] if mode=="rolling" else mode) for w in windows]
        active = [(w,m) for w,m in pairs if m!="WAIT"]
        result = {"active_windows":len(active)}
        for scenario in ("test","stress"):
            rows = [w[scenario][m] for w,m in active]
            result[scenario] = dict(
                trades=sum(r["trades"] for r in rows),
                net_r=round(sum(r["net_r"] for r in rows),3),
                positive_windows=sum(r["net_r"]>0 for r in rows),
                worst_window_dd_r=max((r["closed_drawdown_r"] for r in rows),default=0))
        return result

    totals = {m:summary(m) for m in (*MODES,"rolling")}
    reasons = []
    if any(b.time-a.time!=STEP for a,b in zip(bars,bars[1:])):
        reasons.append("history_gaps")
    if any(b.spread<=0 for b in bars):
        reasons.append("missing_spread")
    for scenario in ("test","stress"):
        row = totals["rolling"][scenario]
        if row["trades"] < 30:
            reasons.append(scenario+"_small_sample")
        if row["net_r"] <= 0 or row["positive_windows"]*2 <= folds:
            reasons.append(scenario+"_unstable")
    return dict(status="REVIEW" if reasons else "RESEARCH_ONLY",flags=reasons,
                bars_per_test=size,summary=totals,windows=windows)
