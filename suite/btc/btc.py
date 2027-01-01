"""BTCUSD M5 research. Absolute price differences, not account P/L. Python 3.9+."""
import argparse
import csv
import json
import math
import random
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path

STEP = 300
# Lookback, maximum holding bars, stop distance in mean ranges, TP/R.
PROFILES = {"scalp": (12, 6, 1.3, 1.4),
            "intraday": (48, 36, 2.0, 1.8),
            "swing": (288, 576, 4.0, 2.2)}
WARMUP = 289


@dataclass(frozen=True)
class Bar:
    time: int
    open: float
    high: float
    low: float
    close: float
    spread: float  # in USD price units, not MT5 points


def check(bars):
    last = 0
    if len(bars) < WARMUP:
        raise ValueError("Need at least 289 completed M5 bars.")
    for b in bars:
        if b.time <= last or b.time % STEP:
            raise ValueError("Expected unique, ascending M5 timestamps.")
        if not (0 < b.low <= b.open <= b.high and b.low <= b.close <= b.high
                and math.isfinite(b.high) and 0 <= b.spread < math.inf):
            raise ValueError("Invalid OHLC or spread at " + str(b.time))
        last = b.time


def fixture(n=2400):
    rng = random.Random(42)
    p = 60000.0
    out = []
    for i in range(n):
        move = (4, -3, 0, 9, -8)[(i // 145) % 5] + rng.gauss(0, 42)
        q = round(p + move, 2)
        out.append(Bar(1740787200 + i * STEP, p, max(p,q)+17, min(p,q)-17, q, 5.0))
        p = q
    return out


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [Bar(int(r["time"]), *(float(r[k]) for k in
                   ("open","high","low","close","spread"))) for r in csv.DictReader(f)]


def signal(bars, i, mode="adaptive"):
    """Completed bars only. Never call this on a developing candle."""
    b = bars[i]
    result = {"bar": b.time, "side": "WAIT", "reason": "no_breakout"}
    if i < WARMUP-1 or b.time-bars[i-WARMUP+1].time != (WARMUP-1)*STEP:
        return dict(result, reason="warmup_or_gap")
    window = bars[i-23:i+1]
    avg = sum(c.high-c.low for c in window)/24
    if avg <= 0 or b.high-b.low > 3*avg:
        return dict(result, reason="flat_or_shock")
    if b.spread <= 0 or b.spread > avg*.15:
        return dict(result, reason="spread")
    # Efficiency = directional movement / distance traveled.
    profiles = list(reversed(PROFILES)) if mode == "adaptive" else [mode]
    for name in profiles:
        length, hold, stop, rr = PROFILES[name]
        past = bars[i-length:i]
        if b.close > max(c.high for c in past):
            side = 1
        elif b.close < min(c.low for c in past):
            side = -1
        else:
            continue
        distance = sum(abs(bars[k].close-bars[k-1].close) for k in range(i-length+1,i+1))
        eff = abs(b.close-past[0].close)/distance if distance else 0
        if eff < {"scalp":.48,"intraday":.32,"swing":.22}[name]:
            result["reason"] = "weak_trend"
            continue
        return dict(result, side="BUY" if side==1 else "SELL", profile=name,
                    reason="channel_breakout", efficiency=round(eff,4),
                    max_spread=avg*.15, max_drift=avg*.5, reference_bid=b.close,
                    distance=avg*stop, reward_r=rr, hold_bars=hold)
    return result


def enter(s, bid, spread, slip, now):
    if (s["side"]=="WAIT" or not 0 <= now-(s["bar"]+STEP) < 60
            or not 0 < spread <= s["max_spread"]
            or not abs(bid-s["reference_bid"]) <= s["max_drift"]):
        return None
    d = 1 if s["side"]=="BUY" else -1
    price = bid + (spread if d==1 else 0) + d*slip
    stop = price - d*s["distance"]
    take = price + d*s["distance"]*s["reward_r"]
    if min(stop,take) <= 0 or spread + 2*slip >= s["distance"]:
        return None
    return dict(profile=s["profile"], direction=d, opened=now, price=price,
                sl=stop, tp=take, expires=s["bar"]+STEP*(1+s["hold_bars"]))


def exit_at(p, low, high, first, last, stamp):
    # Inputs are bid for a long, ask for a short. Resolve ambiguous bars SL first.
    d = p["direction"]
    if (low <= p["sl"] if d==1 else high >= p["sl"]):
        return ("SL", min(first,p["sl"]) if d==1 else max(first,p["sl"]))
    if (high >= p["tp"] if d==1 else low <= p["tp"]):
        return ("TP", p["tp"])
    if stamp >= p["expires"]:
        return ("TIME", last)
    return None


def outcome(p, quote, slip, fee):
    risk = abs(p["price"]-p["sl"])
    return ((quote-p["price"])*p["direction"]-slip-fee)/risk


def replay(bars, mode, start, end, slip, fee):
    trades, pos = [], None
    equity = peak = dd = 0.0
    for i in range(max(WARMUP,start),end):
        b = bars[i]
        if not pos:
            s = signal(bars,i-1,mode)
            pos = enter(s,b.open,b.spread,slip,b.time)
        if not pos:
            continue
        add = b.spread if pos["direction"]==-1 else 0
        hit = exit_at(pos,b.low+add,b.high+add,b.open+add,b.close+add,b.time+STEP)
        if not hit and i==end-1:
            hit = ("END",b.close+add)
        if hit:
            r = outcome(pos,hit[1],slip,fee)
            equity += r
            peak = max(equity,peak)
            dd = max(dd,peak-equity)
            trades.append(r)
            pos = None
    return {"trades":len(trades),"net_r":round(equity,3),
            "closed_drawdown_r":round(dd,3),
            "mean_r":round(statistics.mean(trades),4) if trades else None}


def research(bars, slip, fee):
    if len(bars)<600:
        raise ValueError("At least 600 bars required for chronological holdout.")
    split = WARMUP + int(.7*(len(bars)-WARMUP))
    modes = [*PROFILES,"adaptive"]
    def evaluate(a,b):
        return {m:replay(bars,m,a,b,slip,fee) for m in modes}
    train = evaluate(WARMUP,split)
    eligible = [m for m in modes if train[m]["trades"]>=20 and train[m]["net_r"]>0]
    pick = max(eligible,key=lambda m:train[m]["net_r"]-train[m]["closed_drawdown_r"],
               default="WAIT")
    return dict(holdout_from=bars[split].time, training=train, candidate_from_train=pick,
                holdout=evaluate(split,len(bars)),
                note="Separate flat starts. Descriptive test only. No automatic promotion.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--sample",action="store_true")
    source.add_argument("--csv",type=Path)
    source.add_argument("--mt5",metavar="EXACT_SYMBOL")
    analysis = p.add_mutually_exclusive_group()
    analysis.add_argument("--suite",action="store_true",help="Integrated paper report, journal and local dashboard")
    analysis.add_argument("--research",action="store_true")
    analysis.add_argument("--walk-forward", type=int, metavar="FOLDS")
    analysis.add_argument("--market", action="store_true",help="Closed multi-timeframe report")
    analysis.add_argument("--council",action="store_true",help="Six specialist reviews and a chief for paper research")
    analysis.add_argument("--decision", action="store_true", help="Prepare or review a research case")
    analysis.add_argument("--entry",action="store_true",help="Compare simulated Market, Limit and Stop")
    analysis.add_argument("--management",action="store_true",help="Compare simulated position exits")
    analysis.add_argument("--audit",action="store_true",help="Check data, costs and demo compatibility")
    analysis.add_argument("--memory",action="store_true",help="Journal a simulation and retest one exit hypothesis")
    p.add_argument("--reviews",type=Path,help="Reviewer reports in JSON")
    p.add_argument("--bars",type=int,default=2400)
    p.add_argument("--slip",type=float,default=1.0,help="USD per BTC per fill")
    p.add_argument("--fee",type=float,default=0,help="USD per BTC round trip")
    p.add_argument("--forward",action="store_true",help="Update delayed local M5 paper orders with --mt5 --suite")
    p.add_argument("--watch",action="store_true",help="Run local paper simulation on MT5 quotes")
    a = p.parse_args()
    if not all(0<=v<math.inf for v in (a.slip,a.fee)) or not 289<=a.bars<=100000:
        p.error("Invalid costs or bar count")
    if a.forward and not (a.suite and a.mt5):
        p.error("--forward requires --mt5 and --suite")
    if a.suite:
        a.audit=a.council=a.memory=a.management=a.entry=a.research=True
    if a.reviews and not (a.decision or a.council):
        p.error("--reviews requires --decision or --council")
    if a.watch and (not a.mt5 or a.audit or a.memory or a.management or a.entry or a.council or a.decision or a.market or a.research or a.walk_forward is not None):
        p.error("--watch requires --mt5, without analysis flags")
    broker = None
    if a.sample:
        bars, src = fixture(a.bars), "SYNTHETIC"
    elif a.csv:
        bars, src = read_csv(a.csv), "HISTORICAL_CSV"
    else:
        from feed import mt5_snapshot, watch
        if a.watch:
            return watch(a.mt5,a.slip,a.fee)
        if a.audit or a.council:
            from audit import snapshot
            bars, src, broker = snapshot(a.mt5,a.bars)
        else:
            bars, src = mt5_snapshot(a.mt5,a.bars)
    if a.audit or a.memory or a.management or a.market or a.council or a.decision or a.entry:
        import time
        now = int(time.time())
        bars = [b for b in bars if b.time+STEP <= now]
    check(bars)
    if a.suite and len(bars)<2000:
        raise ValueError("Suite needs 2000+ completed M5 candles")
    res = dict(source=src,execution="LOCAL_SIMULATION_ONLY",count=len(bars),
               gaps=sum(b.time-a.time!=STEP for a,b in zip(bars,bars[1:])),
               latest_closed_bar=signal(bars,len(bars)-1),slip_per_fill=a.slip,
               fee_roundtrip=a.fee)
    if a.market or a.council or a.decision or a.entry:
        from market import analyze
        cutoff = (now//STEP*STEP) if a.mt5 else bars[-1].time+STEP
        res["market"] = analyze(bars,cutoff)
    if a.audit:
        from audit import report
        res["audit"] = report(bars,a.slip,a.fee,broker)
    if a.management:
        from management import report
        res["management"] = report(bars,a.slip,a.fee)
    if a.entry:
        from entry import report
        res["entry"] = report(bars,a.slip,a.fee)
    if a.council:
        from council import evaluate
        res["council"] = evaluate(res,bars,a.reviews,broker)
    if a.decision:
        from decision import evaluate
        res["decision"] = evaluate(res,bars,a.reviews)
    if a.research:
        res["comparison"] = research(bars,a.slip,a.fee)
    if a.walk_forward is not None:
        from validation import validate
        res["walk_forward"] = validate(bars,a.slip,a.fee,a.walk_forward)
    if a.memory:
        from memory import record
        res["memory"] = record(bars,src,a.slip,a.fee)
    if a.forward:
        from forward import update
        res["forward"]=update(res,bars)
    if a.suite:
        from dashboard import publish
        res["suite"]=publish(res)
    print(json.dumps(res,indent=2,allow_nan=False))


if __name__=="__main__":
    sys.modules["btc"] = sys.modules[__name__]
    try:
        main()
    except (ValueError,KeyError,TypeError,OSError,RuntimeError,ImportError,csv.Error) as exc:
        sys.exit("STOP: "+str(exc))
    except KeyboardInterrupt:
        sys.exit(0)
