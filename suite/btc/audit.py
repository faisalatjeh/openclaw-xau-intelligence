"""Read-only BTCUSD preflight. Never grants permission to execute."""
import math
import statistics
from btc import STEP, WARMUP, check
from validation import validate


def snapshot(symbol, n):
    from feed import connect, quotes, history
    api,server,point = connect(symbol)
    try:
        first = api.account_info()
        tick = quotes(api,symbol,server)
        bars = history(api,symbol,point,n,tick)
        spec = api.symbol_info(symbol)
        tick = quotes(api,symbol,server)
        acct = api.account_info()
        if (not first or not acct or acct.login<=0 or first.login!=acct.login
                or acct.server!=server or not spec or spec.point!=point
                or tick.time//STEP*STEP!=bars[-1].time+STEP):
            raise RuntimeError("MT5 snapshot changed. Repeat audit.")
        sizes = [spec.trade_tick_size,spec.volume_min,spec.volume_step,
                 spec.volume_max,spec.trade_contract_size]
        if (not all(0<x<math.inf for x in sizes) or spec.volume_max<spec.volume_min
                or not 0<=spec.trade_stops_level*point<math.inf):
            raise RuntimeError("Invalid BTCUSD contract specification")
        # ENUM_ACCOUNT_TRADE_MODE demo=0, retail hedging=2, full symbol trading=4.
        broker = dict(demo=acct.trade_mode==0,hedging=acct.margin_mode==2,
                      full_trade_mode=spec.trade_mode==4,
                      tick_time=tick.time,spread=tick.ask-tick.bid,point=point,
                      tick_size=spec.trade_tick_size,min_lots=spec.volume_min,
                      max_lots=spec.volume_max,lot_step=spec.volume_step,
                      contract_size=spec.trade_contract_size,
                      stop_gap=spec.trade_stops_level*point,requested=n)
        return bars, "MT5_HISTORY_"+symbol,broker
    finally:
        api.shutdown()


def broker_flags(bars,broker,avg):
    flags=[]
    limit=.15*avg
    if not broker:
        flags.append("offline_no_broker")
    else:
        for field in ("demo","hedging","full_trade_mode"):
            if not broker[field]:
                flags.append("requires_"+field)
        if len(bars)<broker["requested"]:
            flags.append("partial_history")
        if broker["spread"]>limit:
            flags.append("quote_spread_high")
        if broker["stop_gap"]+broker["spread"]+broker["tick_size"]/2>=1.3*avg:
            flags.append("scalp_stop_clearance")
    return flags


def report(bars,slip,fee,broker=None):
    check(bars)
    flags=[]
    missing=sum((b.time-a.time)//STEP-1 for a,b in zip(bars,bars[1:]))
    spreads=sorted(b.spread for b in bars if b.spread>0)
    zeros=len(bars)-len(spreads)
    if missing:
        flags.append("missing_candles")
    if zeros:
        flags.append("missing_spread")
    avg=statistics.mean(b.high-b.low for b in bars[-24:])
    limit=.15*avg
    if bars[-1].spread>limit:
        flags.append("last_spread_high")
    flags.extend(broker_flags(bars,broker,avg))
    scenarios=None
    if len(bars)<WARMUP+1500:
        flags.append("short_history")
    elif not missing and not zeros:
        scenarios=validate(bars,slip,fee,3)["summary"]["adaptive"]
        for name in ("test","stress"):
            row=scenarios[name]
            if row["trades"]<30:
                flags.append(name+"_small_sample")
            if row["net_r"]<=0 or row["positive_windows"]<2:
                flags.append(name+"_unstable")
    return dict(status="HOLD" if flags else "DEMO_REVIEW_ONLY",flags=flags,
                execution_allowed=False,broker=broker,missing_m5=missing,zero_spreads=zeros,
                median_spread=statistics.median(spreads) if spreads else None,
                p95_spread=spreads[math.ceil(.95*len(spreads))-1] if spreads else None,
                spread_limit=limit,assumed_roundtrip_ex_spread=2*slip+fee,
                adaptive_windows_summary=scenarios)
