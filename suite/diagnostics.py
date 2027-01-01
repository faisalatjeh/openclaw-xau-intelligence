"""Read-only, demo-only estimates. This module never publishes an EA vote."""
import math
import re


def probe(path, now):
    try:
        stamp, count, error, timed, unknown = map(int, path.read_text("ascii").split(";"))
    except FileNotFoundError:
        return "Probe not running"
    except (OSError, ValueError):
        return "Unreadable probe"
    if not 0 <= now-stamp <= 60:
        return "Stale probe"
    if error or count < 0:
        return f"MT5 query failed ({error})"
    if min(timed, unknown) < 0 or count != timed+unknown:
        return "Incomplete response"
    if not count:
        return "Query OK · 0 events returned"
    return f"{timed} timed · {unknown} unspecified"


def calendar_status(wire, now):
    try:
        lines = wire.read_text("ascii").splitlines()
        stamp, symbol, _, _, _ = lines[0].split(";")
        if symbol != "XAUUSD" or not 0 <= now-int(stamp) <= 45:
            return "Stale or wrong symbol"
        upcoming = 0
        window = False
        for line in lines[1:]:
            at, code, _, _, _, _, impact = line.split(";")
            if impact == "H":
                continue
            delta = int(at)-now
            if (impact not in ("0","1") or not -1845 <= delta <= 172800
                    or not re.fullmatch("[a-zA-Z0-9_-]{1,100}",code)):
                return "Invalid event"
            upcoming += delta >= 0
            window |= impact == "1" and -900 <= delta <= 960
        if window:
            return "USD blackout window"
        return f"{upcoming} upcoming" if upcoming else "No forward coverage"
    except (OSError, ValueError, IndexError):
        return "Missing or invalid feed"


def margin_reason(value, leverage, free):
    if value is None or not math.isfinite(value) or value < 0:
        return "Calculation unavailable"
    if value == 0:
        return "Zero · extreme leverage" if leverage >= 10**9 else "Zero · unverified"
    if not 0 < free < math.inf or value > free*.2:
        return "Free margin check failed"
    return "Within 20% cap"


def inspect_demo(api, account, wire, now):
    out = dict(calendar=calendar_status(wire, now),
               probe=probe(wire.with_name("CouncilCalendar.txt"), now),
               margin={}, scenarios=[], blocks=[], execution=False)
    blocks = out["blocks"]
    if not out["calendar"].endswith(" upcoming"):
        blocks.append("Calendar")
    if account.trade_mode != 0:
        blocks.append("Demo only")
        return out
    symbol = "BTCUSD"
    tick = api.symbol_info_tick(symbol)
    spec = api.symbol_info(symbol)
    if not (tick and spec and 0 <= now-tick.time <= 10 and 0 < tick.bid < tick.ask < math.inf):
        blocks.append("Quote unavailable")
        return out
    if not (spec.trade_mode==4 and spec.volume_min<=.06<=spec.volume_max and spec.volume_step>0
            and abs(.06-round(.06/spec.volume_step)*spec.volume_step)<=1e-9):
        blocks.append("Volume or symbol")
        return out
    sides = [("BUY",api.ORDER_TYPE_BUY,tick.ask,1),("SELL",api.ORDER_TYPE_SELL,tick.bid,-1)]
    for side, action, price, direction in sides:
        value = api.order_calc_margin(action,symbol,.06,price)
        reason = margin_reason(value,account.leverage,account.margin_free)
        out["margin"][side] = reason
        if reason != "Within 20% cap":
            blocks.append(side+" margin")
    bars = api.copy_rates_from_pos(symbol,api.TIMEFRAME_M5,1,24)
    unit = spec.trade_tick_size
    if (bars is None or len(bars)!=24 or not 0<unit<math.inf or not 0<account.equity<math.inf
            or any(int(b["time"]) != now//300*300-(24-i)*300 or
                   not 0<b["low"]<=b["high"]<math.inf for i,b in enumerate(bars))):
        blocks.append("M5 history or contract")
        return out
    avg = sum(float(b["high"]-b["low"]) for b in bars)/24
    if not 0<avg<math.inf:
        blocks.append("Invalid range")
        return out
    for name,k in (("Scalp",1.3),("Intraday",2),("Swing",4)):
        item = {"name":name}
        for side, action, price, direction in sides:
            sl = round(math.floor((price-direction*k*avg)/unit+.5)*unit,spec.digits)
            loss = api.order_calc_profit(action,symbol,.06,price,sl) if sl>0 else None
            if loss is not None and -math.inf < loss < 0:
                item[side] = -loss/account.equity*100
            else:
                item[side] = None
        out["scenarios"].append(item)
    risks = [r[s] for r in out["scenarios"] for s in ("BUY","SELL")]
    if any(v is None for v in risks):
        blocks.append("Incomplete SL estimate")
    elif min(risks)>.10:
        blocks.append("All stops over budget")
    return out
