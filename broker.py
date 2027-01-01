"""Read-only Exness MT5 preflight for paper plans. Never sends orders."""
import argparse
import json
import math
import time
import sqlite3
from contextlib import closing
from pathlib import Path
from decimal import Decimal, ROUND_FLOOR
from zoneinfo import ZoneInfoNotFoundError

from council import review, read_rows, digest
from decision import decide
from intelligence import analyze, closed, terminal
from macro import load


def positive(x):
    return x is not None and 0<x<math.inf


def identity(api):
    term=api.terminal_info()
    acct=api.account_info()
    if not term or not term.connected or not acct or acct.login<=0:
        raise RuntimeError("MT5 disconnected or account unavailable")
    mode={0:"demo",2:"real"}.get(acct.trade_mode)
    if not mode or "exness" not in acct.server.lower():
        raise RuntimeError("Expected an Exness demo or real account")
    return (acct.login,acct.server,mode,acct.currency),acct


def inventory(api):
    positions=api.positions_get()
    orders=api.orders_get()
    if positions is None or orders is None:
        raise RuntimeError("Incomplete terminal inventory")
    def gold(rows,field):
        return sorted((r.ticket,r.symbol,r.type,getattr(r,field),r.price_open,r.sl,r.tp)
                      for r in rows if r.symbol.startswith("XAUUSD"))
    return gold(positions,"volume"),gold(orders,"volume_current")


def contract(api,symbol):
    s=api.symbol_info(symbol)
    if (not s or not symbol.startswith("XAUUSD") or "247" in symbol
            or s.currency_base!="XAU" or s.currency_profit!="USD"
            or s.trade_contract_size!=100 or not s.visible):
        raise RuntimeError("Show regular XAUUSD with 100 oz contract in Market Watch")
    if (not all(positive(x) for x in (s.volume_min,s.volume_max,s.volume_step,s.point,s.trade_tick_size))
            or s.volume_min>s.volume_max or not 0<=s.trade_stops_level*s.point<math.inf):
        raise RuntimeError("Invalid contract specification")
    return dict(min_lot=s.volume_min,max_lot=s.volume_max,lot_step=s.volume_step,
                tick=s.trade_tick_size,point=s.point,contract_oz=s.trade_contract_size,
                stop_gap=s.trade_stops_level*s.point,trade_mode=s.trade_mode,order_mode=s.order_mode)


def quote(api,symbol,now):
    q=api.symbol_info_tick(symbol)
    if not q or not 0<q.bid<q.ask<math.inf or not -1<=now-q.time<=10:
        raise RuntimeError("Invalid or stale tick")
    return q


def aligned(value,tick):
    return abs(value-round(value/tick)*tick)<=tick*1e-7


def lot_floor(budget,minimum_loss,spec):
    step=Decimal(str(spec["lot_step"]))
    low=Decimal(str(spec["min_lot"]))
    high=Decimal(str(spec["max_lot"]))
    cap=min(high,Decimal(str(budget))*low/Decimal(str(minimum_loss)))
    lots=(cap/step).to_integral_value(rounding=ROUND_FLOOR)*step
    return float(lots) if lots>=low else 0.


def estimate(api,symbol,acct,spec,q,plan,cost,slip,risk,fixed=False):
    if not (0<risk<=.0025 and 0<=cost<math.inf and 0<=slip<math.inf):
        raise ValueError("Invalid cost, slippage or risk fraction")
    if not positive(acct.equity) or not positive(acct.margin_free):
        return None,["no_free_margin_or_equity"]
    kind=plan["kind"]
    if kind not in ("MARKET","LIMIT","STOP") or plan["side"] not in ("BUY","SELL"):
        return None,["invalid_kind_or_side"]
    flag={"MARKET":1,"LIMIT":2,"STOP":4}[kind]
    if spec["trade_mode"]!=4 or (spec["order_mode"] & (flag|16|32))!=(flag|16|32):
        return None,["symbol_permissions"]
    d=1 if plan["side"]=="BUY" else -1
    action=api.ORDER_TYPE_BUY if d>0 else api.ORDER_TYPE_SELL
    current=q.ask if d>0 else q.bid
    spread=q.ask-q.bid
    reference=plan["price"]
    sl,tp=plan["sl"],plan["tp"]
    price=current if kind=="MARKET" else reference
    if not all(positive(x) and aligned(x,spec["tick"]) for x in (price,sl,tp)):
        return None,["price_off_grid"]
    if spread>plan["spread"]*2+1e-9:
        return None,["wide_spread"]
    if kind=="MARKET" and abs(price-reference)>.2*abs(reference-sl):
        return None,["price_moved"]
    if kind!="MARKET":
        sign=d if kind=="STOP" else -d
        if sign*(price-current)<=spec["stop_gap"]:
            return None,["pending_trigger_invalid"]
    loss=d*(price-sl)
    gain=d*(tp-price)
    if min(loss,gain)<=spec["stop_gap"]+spread:
        return None,["stop_distance"]
    # Cost already includes normal friction. Slip is extra adverse movement per fill.
    extra=0 if kind=="LIMIT" else slip
    stressed=price+d*extra
    adverse=sl-d*(slip+cost)
    favorable=tp-d*(slip+cost)
    if min(stressed,adverse,favorable)<=0 or d*(favorable-stressed)<1.25*d*(stressed-adverse):
        return None,["stress_rr"]
    def pnl(lots,exit_price):
        return api.order_calc_profit(action,symbol,lots,stressed,exit_price)
    first=pnl(spec["min_lot"],adverse)
    if first is None or not positive(-first):
        return None,["loss_estimate_failed"]
    budget=acct.equity if fixed else acct.equity*risk
    volume=.06 if fixed else lot_floor(budget,-first,spec)
    if fixed and not (spec["min_lot"]<=volume<=spec["max_lot"]
                      and aligned(volume,spec["lot_step"])):
        return None,["fixed_lot_unsupported"]
    if not volume:
        return None,["minimum_lot_over_budget"]
    downside=pnl(volume,adverse)
    upside=pnl(volume,favorable)
    margin=api.order_calc_margin(action,symbol,volume,stressed)
    if (downside is None or not positive(-downside) or not positive(upside)
            or -downside>budget or upside<1.25*(-downside)):
        return None,["risk_recheck_failed"]
    if not positive(margin) or margin>.2*acct.margin_free:
        return None,["margin_limit_or_unavailable"]
    return dict(lots=volume,estimated_loss=-downside,estimated_gain=upside,
                estimated_margin=margin,stress_rr=upside/(-downside),
                reference=price,stress_entry=stressed,stop=sl,target=tp),[]


def inspect(api,symbol,expected,overlay=None,first=None,second=None,cost=.10,
            slip=.05,risk=.0025,clock=time.time,context=None,inbox=None,fixed=False):
    initial,acct=identity(api)
    if initial[2]!=expected:
        raise RuntimeError("Active account differs from --expect")
    spec=contract(api,symbol)
    before=inventory(api)
    q=quote(api,symbol,clock())
    flags=[]
    if before[0]:
        flags.append("existing_gold_position")
    if before[1]:
        flags.append("existing_gold_order")
    if spec["trade_mode"]!=4:
        flags.append("symbol_not_full_trade")
    if not acct.trade_allowed or not acct.trade_expert:
        flags.append("account_permissions")
    if not positive(acct.margin_free) or not positive(acct.equity):
        flags.append("no_free_margin_or_equity")
    council=None
    estimate_data=None
    fingerprint=None
    if overlay is None:
        flags.append("inspection_only_no_macro")
    else:
        if isinstance(getattr(overlay,"stream",None),str) and overlay.stream!=digest(initial):
            raise RuntimeError("Macro feed belongs to a different account")
        data,stamp=terminal(api,symbol)
        stamp-=stamp%60
        analysis=overlay.apply(analyze(data,stamp))
        latest=closed(data["M1"],60,stamp)
        analysis["decision"]=decide(analysis,latest[-1] if latest else None,cost)
        analysis.update(cost_per_oz=cost,macro_source="USER_FILE")
        council=review(analysis,"MT5_"+symbol,first,second,now=clock())
        if context is not None:
            context.update(data=data,stamp=stamp,stream=digest([initial,symbol]))
        if inbox is not None:
            key=council["snapshot"]
            a,b=[inbox/(key+"."+stage+".json") for stage in ("first","second")]
            if a.is_file():
                try:
                    council=review(analysis,"MT5_"+symbol,read_rows(a),
                                   read_rows(b) if b.is_file() else None,now=clock())
                except (OSError,ValueError,TypeError,KeyError):
                    flags.append("invalid_review_file")
        chief=council["chief"]
        flags.extend(chief["blockers"])
        if not flags:
            p=chief["plan"]
            fingerprint=digest([expected,symbol,stamp])
            q=quote(api,symbol,clock())
            estimate_data,reasons=estimate(api,symbol,acct,spec,q,p,cost,slip,risk,fixed)
            flags.extend(reasons)
    last=quote(api,symbol,clock())
    after=inventory(api)
    final,current=identity(api)
    if final!=initial or spec!=contract(api,symbol):
        raise RuntimeError("Account or contract changed during inspection")
    if before!=after:
        flags.append("inventory_changed")
    if not current.trade_allowed or not current.trade_expert:
        flags.append("account_permissions")
    if last.time<q.time or (last.ask,last.bid)!=(q.ask,q.bid):
        flags.append("quote_changed")
    if council and not stamp<=clock()<stamp+60:
        flags.append("expired_snapshot")
    if estimate_data and (not positive(current.equity) or not positive(current.margin_free)
            or estimate_data["estimated_loss"]>current.equity*(1 if fixed else risk)
            or estimate_data["estimated_margin"]>.2*current.margin_free):
        flags.append("budget_changed")
    return dict(status="HOLD" if flags else "PAPER_CHECK_ONLY",execution=False,
                account_type=expected,currency=initial[3],symbol=symbol,contract=spec,
                gold_positions=len(after[0]),gold_pending=len(after[1]),tick_utc=last.time,
                spread=last.ask-last.bid,cost_per_oz=cost,extra_slip_per_fill=slip,
                risk_fraction=None if fixed else risk,flags=list(dict.fromkeys(flags)),council=council,
                case_id=fingerprint,estimate=None if flags else estimate_data)


def once(result,path):
    """Suppress repeated paper proposals on this host. Never stores account IDs."""
    if result["status"]!="PAPER_CHECK_ONLY":
        return result
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with closing(sqlite3.connect(path,timeout=5)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS seen(id TEXT PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP)")
        inserted=db.execute("INSERT OR IGNORE INTO seen(id) VALUES(?)",
                            (result["case_id"],)).rowcount
    if not inserted:
        return dict(result,status="HOLD",flags=["duplicate_paper_case"],estimate=None)
    return result


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--expect",required=True,choices=["demo","real"])
    cli.add_argument("--symbol",default="XAUUSD")
    cli.add_argument("--macro")
    cli.add_argument("--reviews")
    cli.add_argument("--challenges")
    cli.add_argument("--cost",type=float,default=.10)
    cli.add_argument("--slip",type=float,default=.05)
    cli.add_argument("--risk",type=float,default=.0025)
    args=cli.parse_args()
    if (args.challenges and not args.reviews) or (args.reviews and not args.macro):
        cli.error("Use --macro before --reviews and --reviews before --challenges")
    if not (0<args.risk<=.0025 and 0<=args.cost<math.inf and 0<=args.slip<math.inf):
        cli.error("Invalid cost, slippage or risk fraction")
    try:
        news=load(args.macro) if args.macro else None
        first=read_rows(args.reviews) if args.reviews else None
        second=read_rows(args.challenges) if args.challenges else None
        import MetaTrader5 as api
        if not api.initialize():
            cli.error("MT5 initialization failed")
        try:
            result=inspect(api,args.symbol,args.expect,news,first,second,args.cost,args.slip,args.risk)
        finally:
            api.shutdown()
        result=once(result,Path.home()/".openclaw-xau-intelligence"/"checks.sqlite3")
        print(json.dumps(result,indent=2,allow_nan=False))
    except (sqlite3.Error,ValueError,ImportError,RuntimeError,TypeError,KeyError,AttributeError,OSError,ZoneInfoNotFoundError) as exc:
        cli.error(str(exc))
