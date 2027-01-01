"""Persistent, delayed M5 paper orders. No trading API."""
from contextlib import closing
import hashlib
import json
import sqlite3
import time
from btc import STEP
from council import ROLES
from entry import simulate, KINDS
from memory import DB, encode


def fingerprint(bars):
    return hashlib.sha256(encode([vars(b) for b in bars]).encode()).hexdigest()


def advance(state,bars):
    trade=state["active"]
    if not trade:
        return
    anchor=trade["plan"]["start"]-STEP
    i=next((j for j,b in enumerate(bars) if b.time==anchor),None)
    if i is None:
        # The decision candle just closed. The next candle is still developing.
        if bars[-1].time+STEP==anchor:
            return
        raise ValueError("Missing paper anchor. Load more M5 history.")
    seen=trade["seen"]
    if seen and fingerprint(bars[i:i+seen])!=trade["digest"]:
        raise ValueError("Paper history changed. State preserved.")
    info={}
    status,net,j=simulate(trade["plan"],bars,i,len(bars),info)
    if status=="DATA_GAP":
        raise ValueError("Gap in paper history. State preserved.")
    trade.update(info)
    if status=="INCOMPLETE":
        trade.update(status="OPEN" if info else "PENDING",seen=len(bars)-i,
                     digest=fingerprint(bars[i:]))
        return
    trade.update(status=status,net_r=net,resolved_bar=bars[j].time)
    state["last"]=trade
    state["active"]=None
    if info:
        state["closed"]+=1
        state["net_r"]+=net
        day=bars[j].time//86400
        if state.get("day")!=day:
            state.update(day=day,daily_r=0)
        state["daily_r"]+=net


def update(res,bars,path=DB.with_name("forward.sqlite"),clock=time.time):
    stream=res["source"]
    if not stream.startswith("MT5_HISTORY_BTCUSD"):
        raise ValueError("Forward paper mode requires MT5 BTCUSD")
    end=bars[-1].time+STEP
    council=res["council"]
    chief=council["chief"]
    audit=res["audit"]
    entry=res["entry"]
    with closing(sqlite3.connect(path,timeout=10)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS books(source TEXT PRIMARY KEY, data TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS history(source TEXT, decision INTEGER, data TEXT, PRIMARY KEY(source,decision))")
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT data FROM books WHERE source=?",(stream,)).fetchone()
        state=json.loads(row[0]) if row else dict(active=None,last=None,closed=0,net_r=0,asof=0)
        if end<state["asof"]:
            raise ValueError("Out-of-order paper snapshot")
        state["asof"]=end
        prior=state["active"]
        advance(state,bars)
        if prior:
            db.execute("INSERT OR REPLACE INTO history VALUES(?,?,?)",(stream,prior["decision"],encode(prior)))
        side=chief["paper_side"]
        reason="WAIT"
        if state["active"]:
            reason="POSITION_OR_PENDING"
        elif state.get("accepted")==end:
            reason="DUPLICATE"
        elif not end<=clock()<end+STEP:
            reason="EXPIRED"
        elif state.get("day")==end//86400 and state["daily_r"]<=-2:
            reason="DAILY_STOP"
        elif (audit["status"]=="DEMO_REVIEW_ONLY" and not audit["flags"]
              and council["mode"]=="SUPPLIED_REVIEWS" and not chief["blockers"]
              and chief["verdicts"]==dict.fromkeys(ROLES,"PASS")
              and chief["status"]=="PAPER_REVIEW_ONLY" and side in ("BUY","SELL")
              and entry["review"] in KINDS and res["latest_closed_bar"]["bar"]==end-STEP
              and res["latest_closed_bar"]["side"]==side):
            plan=dict(entry["alternatives"][entry["review"]])
            if plan["direction"]!=(1 if side=="BUY" else -1) or plan["start"]!=end:
                raise ValueError("Mismatched paper plan")
            # Never simulate a fill on a candle already in progress at approval.
            plan["start"]+=STEP
            plan["until"]+=STEP
            active=dict(decision=end,snapshot=council["snapshot"],side=side,plan=plan,
                        status="PENDING",seen=0)
            db.execute("INSERT INTO history VALUES(?,?,?)",(stream,end,encode(active)))
            state.update(accepted=end,active=active)
            reason="QUEUED"
        db.execute("INSERT OR REPLACE INTO books VALUES(?,?)",(stream,encode(state)))
        return dict(state,action=reason,execution_allowed=False)
