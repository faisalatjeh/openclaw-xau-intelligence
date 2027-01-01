"""Closed-candle BTCUSD market diagnostics. All timestamps are UTC seconds."""
from btc import Bar, STEP, check

FRAMES = {"M5": 1, "M15": 3, "H1": 12, "H4": 48}
HISTORY = 29


def completed(bars, n, asof):
    """Return only the contiguous suffix ending at the last expected boundary."""
    width = STEP*n
    end = asof//width*width
    eligible = [b for b in bars if b.time < end]
    result = []
    for i in range(len(eligible), n-1, -n):
        group = eligible[i-n:i]
        if any(b.time != end-width+j*STEP for j,b in enumerate(group)):
            break
        result.append(Bar(end-width,group[0].open,max(b.high for b in group),
                          min(b.low for b in group),group[-1].close,group[-1].spread))
        end -= width
        if len(result)==HISTORY:
            break
    return result[::-1]


def event(bars):
    prior = bars[-21:-1]
    hi, lo = max(b.high for b in prior), min(b.low for b in prior)
    b = bars[-1]
    if b.close > hi:
        label = "BREAK_UP"
    elif b.close < lo:
        label = "BREAK_DOWN"
    elif b.high > hi and b.low < lo:
        label = "BOTH_REJECTED"
    elif b.high > hi:
        label = "FALSE_UP"
    elif b.low < lo:
        label = "FALSE_DOWN"
    else:
        label = "INSIDE"
    return dict(event=label, resistance=hi, support=lo)


def describe(bars, n):
    if len(bars)<HISTORY:
        return dict(status="INSUFFICIENT_OR_GAP", contiguous=len(bars))
    prev, recent = bars[-20:-10], bars[-10:]
    def edges(block):
        return max(b.high for b in block), min(b.low for b in block)
    h0,l0 = edges(prev)
    h1,l1 = edges(recent)
    structure = "HH_HL" if h1>h0 and l1>l0 else "LH_LL" if h1<h0 and l1<l0 else "MIXED"
    path = sum(abs(b.close-a.close) for a,b in zip(bars[-21:-1],bars[-20:]))
    drift = (bars[-1].close-bars[-21].close)/path if path else 0
    if structure=="HH_HL" and drift>=.30:
        trend = "BULLISH"
    elif structure=="LH_LL" and drift<=-.30:
        trend = "BEARISH"
    else:
        trend = "SIDEWAYS" if abs(drift)<.20 else "MIXED"
    tr = [max(b.high,a.close)-min(b.low,a.close) for a,b in zip(bars,bars[1:])]
    atr, before = sum(tr[-14:])/14, sum(tr[-28:-14])/14
    ratio = atr/before if before else None
    if not atr or not before:
        vol = "UNDEFINED"
    elif tr[-1]>3*sum(tr[-15:-1])/14 or ratio>=2:
        vol = "SHOCK"
    else:
        vol = "EXPANDING" if ratio>=1.3 else "QUIET" if ratio<=.7 else "NORMAL"
    return dict(status="OK",end_utc=bars[-1].time+n*STEP,trend=trend,
                structure=structure,efficiency=round(drift,4),atr14=round(atr,6),
                atr_ratio=round(ratio,4) if ratio is not None else None,
                volatility=vol,**event(bars))


def assess(frames, spread):
    # A quality grade describes confluence, never probability or account sizing.
    missing = [k for k in FRAMES if frames[k]["status"]!="OK"]
    if missing:
        return dict(grade="WAIT",reasons=["missing_"+k for k in missing])
    m = frames["M5"]
    expected = {"BREAK_UP":"BULLISH","BREAK_DOWN":"BEARISH"}.get(m["event"])
    reasons = []
    if not expected:
        reasons.append("no_confirmed_break")
    if not 0 < spread <= .15*m["atr14"]:
        reasons.append("spread")
    for key in FRAMES:
        f = frames[key]
        if f["volatility"] in ("SHOCK","UNDEFINED"):
            reasons.append("volatility_"+key)
        if expected:
            if f["trend"]!=expected:
                reasons.append("trend_"+key)
            if f["event"] in ("BOTH_REJECTED",
                              "FALSE_UP" if expected=="BULLISH" else "FALSE_DOWN",
                              "BREAK_DOWN" if expected=="BULLISH" else "BREAK_UP"):
                reasons.append("conflict_"+key)
    return dict(grade="WAIT" if reasons else "ALIGNED_FOR_REVIEW",
                reasons=reasons,break_direction=expected)


def analyze(bars, asof):
    closed = [b for b in bars if b.time+STEP<=asof]
    check(closed)
    frames = {k:describe(completed(closed,n,asof),n) for k,n in FRAMES.items()}
    return dict(asof_utc=asof,frames=frames,
                quality=assess(frames,closed[-1].spread))
