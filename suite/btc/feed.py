"""Read quotes only from an already running, logged-in desktop terminal."""
import json
import math
import re
import sqlite3
import time
from pathlib import Path
from btc import Bar, STEP, WARMUP, check, enter, exit_at, outcome, signal


def connect(symbol):
    if not re.fullmatch(r"BTCUSD(?:[mcrz]|[._-][A-Za-z0-9]{1,8})?", symbol):
        raise ValueError("Use the exact BTCUSD symbol or its Exness suffix.")
    try:
        import MetaTrader5 as api
    except ImportError:
        raise RuntimeError("Install MetaTrader5 for Python on the Windows MT5 host.")
    if not api.initialize():
        raise RuntimeError("Cannot connect to MT5.")
    try:
        acct = api.account_info()
        if not acct or "exness" not in acct.server.lower():
            raise RuntimeError("Expected an Exness MT5 server.")
        spec = api.symbol_info(symbol)
        if not spec or not spec.visible or spec.currency_base!="BTC" or spec.currency_profit!="USD":
            raise RuntimeError("Show the exact BTCUSD symbol in MT5 Market Watch first.")
        if not 0 < spec.point < math.inf:
            raise RuntimeError("Invalid point size")
        return api, acct.server, spec.point
    except Exception:
        api.shutdown()
        raise


def quotes(api,symbol,server):
    account = api.account_info()
    terminal = api.terminal_info()
    if not account or account.server!=server or not terminal or not terminal.connected:
        raise RuntimeError("MT5 disconnected or server changed.")
    t = api.symbol_info_tick(symbol)
    if not t or not 0<t.bid<t.ask<math.inf or not -2 <= time.time()-t.time <= 30:
        raise RuntimeError("Missing, stale or invalid quote. Check UTC clock and connection.")
    return t


def history(api,symbol,point,n,t):
    rows = api.copy_rates_from_pos(symbol,api.TIMEFRAME_M5,1,n)
    if rows is None:
        raise RuntimeError("MT5 history unavailable")
    bars = [Bar(int(r["time"]),float(r["open"]),float(r["high"]),float(r["low"]),
                float(r["close"]),float(r["spread"])*point) for r in rows]
    check(bars)
    if bars[-1].time+STEP != t.time//STEP*STEP:
        raise RuntimeError("Waiting for matching completed M5 bars.")
    return bars


def mt5_snapshot(symbol,n):
    api,server,point = connect(symbol)
    try:
        t = quotes(api,symbol,server)
        bars = history(api,symbol,point,n,t)
        return bars, "MT5_HISTORY_"+symbol
    finally:
        api.shutdown()


def tick(db, stream, t, s, slip, fee):
    """Transactional paper state. Multiple callers cannot enter twice per closed bar."""
    db.execute("BEGIN IMMEDIATE")
    with db:
        row = db.execute("SELECT state FROM book WHERE stream=?",(stream,)).fetchone()
        state = json.loads(row[0]) if row else {"pos":None,"bar":0,"time":0}
        if t.time < state["time"] or t.time//STEP*STEP != s["bar"]+STEP:
            raise RuntimeError("Quote/bar mismatch or out-of-order tick")
        if state.get("day") != t.time//86400:
            state.update(day=t.time//86400,net=0.0)
        events = []
        if state["time"] and t.time-state["time"]>30 and state["pos"]:
            events.append({"event":"QUOTE_GAP","seconds":t.time-state["time"]})
        state["time"] = int(t.time)
        p = state["pos"]
        if p:
            q = t.bid if p["direction"]==1 else t.ask
            fill = exit_at(p,q,q,q,q,t.time)
            if fill:
                r = outcome(p,fill[1],p["slip"],p["fee"])
                state["net"] += r
                state["pos"] = None
                events.append(dict(event=fill[0],quote=fill[1],net_r=r,position=p))
        if s["bar"] > state["bar"]:
            state["bar"] = s["bar"]
            if not p and state["net"] > -2:
                order = enter(s,t.bid,t.ask-t.bid,slip,t.time)
                if order:
                    state["pos"] = dict(order,slip=slip,fee=fee)
            reason = ("position_active" if p else "daily_stop" if state["net"]<=-2
                      else s["reason"] if s["side"]=="WAIT" else "expired_or_cost_or_drift")
            events.append(dict(event="OPEN" if not p and state["pos"] else "WAIT",
                               signal=s,position=state["pos"],
                               reason="paper_fill" if not p and state["pos"] else reason))
        db.execute("INSERT OR REPLACE INTO book VALUES (?,?)",(stream,json.dumps(state)))
        for e in events:
            e.update(time=t.time,mode="PAPER_ONLY",symbol=stream.split("/")[-1])
            db.execute("INSERT INTO journal VALUES (?,?,?)",(stream,t.time,json.dumps(e)))
        return events


def database(path):
    db = sqlite3.connect(path,timeout=5)
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS book(stream TEXT PRIMARY KEY,state TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS journal(stream TEXT,stamp INTEGER,event TEXT)")
    return db


def watch(symbol,slip,fee):
    folder = Path.home()/".openclaw-btc-mt5"
    folder.mkdir(exist_ok=True,mode=0o700)
    db = database(folder/"paper.sqlite")
    api,server,point = connect(symbol)
    try:
        s = None
        while True:
            t = quotes(api,symbol,server)
            if not s or s["bar"]+STEP!=t.time//STEP*STEP:
                bars = history(api,symbol,point,WARMUP,t)
                s = signal(bars,len(bars)-1)
                t = quotes(api,symbol,server)
            for e in tick(db,server+"/"+symbol,t,s,slip,fee):
                print(json.dumps(e),flush=True)
            time.sleep(1)
    finally:
        api.shutdown()
        db.close()
