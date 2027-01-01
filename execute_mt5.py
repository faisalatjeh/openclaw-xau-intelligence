"""Explicit local opt-in for fixed 0.06 XAUUSD market orders. No automatic account switching."""
import argparse
import time
from contextlib import closing

import broker
import council
import macro
import reviewers
from feed import OUTPUT
from learning import DEFAULT, connect, encode

BOOK=DEFAULT.parent/"execution.sqlite3"
STOP=DEFAULT.parent/"STOP_EXECUTION"
LOT=.06
MAGIC=110060


def halted(path):
    return (path.parent/STOP.name).exists()


def guard(api,pin):
    account,acct=broker.identity(api)
    term=api.terminal_info()
    if (account!=pin or not acct.trade_allowed or not acct.trade_expert or
            not term.connected or not term.trade_allowed or term.tradeapi_disabled):
        raise RuntimeError("Account changed or automated trading unavailable")
    return acct


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS attempts(
        id TEXT PRIMARY KEY, status TEXT, evidence TEXT, result TEXT,
        created TEXT DEFAULT CURRENT_TIMESTAMP)""")


def ensure_clear(db):
    if db.execute("SELECT 1 FROM attempts WHERE status='UNRESOLVED'").fetchone():
        raise RuntimeError("Unresolved order. Check MT5 history and positions before acknowledgement.")


def submit(api,pin,result,ctx,path=BOOK,clock=time.time):
    symbol=result["symbol"]
    stamp=ctx["stamp"]
    if (halted(path) or stamp%300 or result["status"]!="PAPER_CHECK_ONLY" or result["flags"]
            or result["account_type"]!=pin[2] or ctx["stream"]!=council.digest([pin,symbol])
            or not stamp<=clock()<stamp+60):
        return "HOLD"
    packet=result["council"]
    p=packet["chief"]["plan"]
    est=result["estimate"]
    if (not p or p["kind"]!="MARKET" or p["created"]!=stamp or p["expires"]<=clock()
            or p["side"] not in ("BUY","SELL") or p!=packet["proposed"]
            or not est or est["lots"]!=LOT or result["risk_fraction"] is not None):
        return "HOLD"
    for stage in ("initial","challenges"):
        rows=packet[stage]
        if set(rows)!=set(council.ROLES) or any(r["vote"]!="PASS" for r in rows.values()):
            return "HOLD"
    info=api.symbol_info(symbol)
    if not info.filling_mode & 1:
        return "FOK_UNAVAILABLE"
    action=api.ORDER_TYPE_BUY if p["side"]=="BUY" else api.ORDER_TYPE_SELL
    request=dict(action=api.TRADE_ACTION_DEAL,symbol=symbol,type=action,volume=LOT,
                 sl=round(float(p["sl"]),info.digits),tp=round(float(p["tp"]),info.digits),magic=MAGIC,comment="XAU-local",
                 type_filling=api.ORDER_FILLING_FOK,type_time=api.ORDER_TIME_GTC,
                 deviation=int(.05/info.point))
    if info.trade_exemode!=api.SYMBOL_TRADE_EXECUTION_MARKET:
        request["price"]=float(est["reference"])
    guard(api,pin)
    check=api.order_check(request)
    if not check or check.retcode!=0:
        return "CHECK_REJECTED"
    key=council.digest([pin,stamp])
    with closing(connect(path)) as db,db:
        setup(db)
        db.execute("BEGIN IMMEDIATE")
        ensure_clear(db)
        if db.execute("SELECT 1 FROM attempts WHERE id=?",(key,)).fetchone():
            return "DUPLICATE"
        acct=guard(api,pin)
        spec=broker.contract(api,symbol)
        q=broker.quote(api,symbol,clock())
        latest,flags=broker.estimate(api,symbol,acct,spec,q,p,.10,.05,.0025,fixed=True)
        if (flags or spec!=result["contract"] or latest["reference"]!=est["reference"]
                or any(broker.inventory(api)) or halted(path) or not stamp<=clock()<stamp+60):
            return "CONDITIONS_CHANGED"
        evidence=encode(dict(account=pin[2],request=request,estimate=latest,snapshot=packet["snapshot"]))
        db.execute("INSERT INTO attempts(id,status,evidence) VALUES (?,'UNRESOLVED',?)",(key,evidence))
        db.commit()  # Persist before IPC. A crash must never automatically retry this request.
        guard(api,pin)
        if halted(path) or not stamp<=clock()<stamp+60 or any(broker.inventory(api)):
            db.execute("UPDATE attempts SET status='CANCELLED' WHERE id=?",(key,))
            return "CANCELLED"
        guard(api,pin)
        response=api.order_send(request)
        if response is None:
            raise RuntimeError("Unknown order response. Inspect MT5.")
        receipt=dict(retcode=response.retcode,order=response.order,deal=response.deal,volume=response.volume)
        db.execute("UPDATE attempts SET result=? WHERE id=?",(encode(receipt),key))
        db.commit()
        guard(api,pin)
        positions,orders=broker.inventory(api)
        if (response.retcode!=api.TRADE_RETCODE_DONE or response.volume!=LOT or not response.deal
                or orders or len(positions)!=1 or positions[0][1:4]!=(symbol,action,LOT)
                or positions[0][5:]!=(request["sl"],request["tp"])):
            raise RuntimeError("Broker result or SL/TP unverified. Inspect MT5 immediately.")
        db.execute("UPDATE attempts SET status='FILLED' WHERE id=?",(key,))
        return "FILLED"


def cycle(api,pin,symbol,model,path=BOOK):
    guard(api,pin)
    ctx={}
    def inspect(context,first=None,second=None):
        overlay=macro.load(OUTPUT)
        if overlay.stream!=council.digest(pin):
            raise RuntimeError("Use the MT5 feed for this account")
        return broker.inspect(api,symbol,pin[2],overlay,first,second,context=context,fixed=True)
    initial=inspect(ctx)
    plan=initial["council"]["proposed"]
    if not plan or plan["kind"]!="MARKET":
        return dict(status="HOLD",flags=initial["flags"]+["market_setup_required"])
    result=reviewers.run(path,model,ctx,initial,inspect,lambda:halted(path),mode=pin[2])
    return dict(status=submit(api,pin,result,ctx,path),flags=result["flags"])


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--on",choices=("demo","real"))
    mode.add_argument("--stop",action="store_true")
    mode.add_argument("--resume",action="store_true")
    mode.add_argument("--history",action="store_true")
    mode.add_argument("--acknowledge",metavar="ATTEMPT_ID")
    cli.add_argument("--symbol",default="XAUUSD")
    cli.add_argument("--local-model")
    args=cli.parse_args()
    BOOK.parent.mkdir(parents=True,exist_ok=True)
    if args.stop:
        STOP.touch()
        print("Stop requested for demo and real. Existing orders and positions remain.")
        return
    with closing(connect(BOOK)) as db,db:
        setup(db)
        if args.history:
            for row in db.execute("SELECT * FROM attempts ORDER BY rowid DESC LIMIT 20"):
                print(encode(row))
            return
        if args.acknowledge:
            if not halted(BOOK):
                cli.error("Stop all execution processes and reconcile MT5 first")
            if not db.execute("UPDATE attempts SET status='ACKNOWLEDGED' WHERE id=? AND status='UNRESOLVED'",
                              (args.acknowledge,)).rowcount:
                cli.error("No matching unresolved attempt")
            return
        ensure_clear(db)
    if args.resume:
        STOP.unlink(missing_ok=True)
        print("Stop cleared. No process started.")
        return
    if halted(BOOK) or not args.local_model:
        cli.error("Check stop marker and specify --local-model")
    import MetaTrader5 as api
    if not api.initialize():
        cli.error("MT5 unavailable")
    try:
        pin=broker.identity(api)[0]
        if pin[2]!=args.on:
            cli.error("Active account does not match --on")
        while not halted(BOOK):
            print(encode(dict(account=args.on,lot=LOT,**cycle(api,pin,args.symbol,args.local_model))),flush=True)
            for _ in range(10):
                if halted(BOOK):
                    return
                time.sleep(1)
    finally:
        api.shutdown()


if __name__=="__main__":
    main()
