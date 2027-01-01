"""Local XAU paper supervisor. MT5 is only a source of observations."""
import argparse
import html
import json
import os
import time
from contextlib import closing
from pathlib import Path

import broker
import reviewers
import council
import intelligence
import macro
from decision import History, PROFILES, decide
from learning import DEFAULT, connect, encode, save
from management import cancelled, step


def advance(state, history, stamp, overlay, result):
    last=state.get("stamp",stamp)
    rows=history.rows["M1"]
    if stamp<last or not rows or rows[-1].ts+60!=stamp:
        raise ValueError("Stale M1 or clock rollback")
    p=state.get("position")
    events=[]
    if p and stamp>last:
        start=next((i for i,b in enumerate(rows) if b.ts==last-60),None)
        if start is None or any(b.ts!=a.ts+60 for a,b in zip(rows[start:],rows[start+1:])):
            raise ValueError("M1 gap, paper position frozen")
        for i in range(start+1,len(rows)):
            bar,prev=rows[i],rows[i-1]
            if bar.ts<p["created"]:
                continue
            market=overlay.apply(history.at(bar.ts))
            frame=market["frames"][PROFILES[p["profile"]][0]]
            if "fill" not in p and (overlay.cancel(p,bar.ts) or
                                    cancelled(p,decide(market,prev),bar.ts)):
                events.append([bar.ts,"EXPIRED" if bar.ts>=p["expires"] else "CANCEL"])
                p=None
                break
            before=dict(p)
            outcome=step(p,"combined",bar,prev,frame if frame.get("end")==bar.ts else None,.10)
            if outcome:
                events.append([bar.ts,*outcome,dict(p)])
                p=None
                break
            if p!=before:
                events.append([bar.ts,"FILL" if "fill" not in before else "MANAGE",dict(p)])
    if p and "fill" not in p and stamp>=p["created"]:
        if overlay.cancel(p,stamp) or cancelled(p,decide(overlay.apply(history.at(stamp)),rows[-1]),stamp):
            events.append([stamp,"EXPIRED" if stamp>=p["expires"] else "CANCEL"])
            p=None
    if events and not p:
        state["blocked"]=stamp
    if (not p and stamp%300==0 and state.get("blocked")!=stamp
            and result["status"]=="PAPER_CHECK_ONLY" and not result["flags"]
            and result["estimate"] and not result["execution"]):
        plan=result["council"]["chief"]["plan"]
        if plan and plan["created"]==stamp:
            p=dict(plan,created=stamp+60,expires=plan["expires"]+60)
            events.append([stamp,"NEW",dict(p)])
            state["blocked"]=stamp
    state.update(stamp=stamp,position=p)
    return events


def atomic(path,body):
    tmp=path.with_suffix(".tmp."+str(os.getpid()))
    tmp.write_text(body,encoding="utf8")
    tmp.replace(path)


def publish(root,view,packet=None):
    atomic(root/"request.json",encode(packet or {}))
    atomic(root/"dashboard.html",'''<!doctype html><meta charset="utf-8">
<meta http-equiv="refresh" content="10"><title>XAU Paper</title>
<style>body{background:#101923;color:#d9e9f6;font:16px system-ui;margin:5%}
h1{color:#ffcf77}pre{line-height:1.5;white-space:pre-wrap}</style>
<h1>XAUUSD · SIMULASI · Eksekusi OFF</h1>
<p>Snapshot terakhir. Periksa waktu UTC untuk memastikan proses masih aktif.</p><pre>'''
           +html.escape(json.dumps(view,indent=2))+"</pre>")


def update(path,action,ctx=None,result=None,overlay=None,error=None):
    with closing(connect(path)) as db,db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS supervisor(id INTEGER PRIMARY KEY, body TEXT)")
        row=db.execute("SELECT body FROM supervisor WHERE id=1").fetchone()
        state=json.loads(row[0]) if row else dict(stopped=False,position=None,status="IDLE")
        def public():
            return {k:v for k,v in state.items() if k not in ("stream","blocked","signature")}
        if action=="status":
            return public()
        packet=None
        events=[]
        if action=="stop":
            state.update(stopped=True,status="STOPPED")
            if state["position"] and "fill" not in state["position"]:
                state.update(position=None,blocked=state["stamp"])
                events.append(["STOP_CANCEL"])
        elif state["stopped"] and action!="resume":
            return public()
        elif action=="resume":
            state.update(stopped=False,status="IDLE")
        elif error:
            state.update(status="HOLD",flags=[error])
        else:
            stamp=ctx["stamp"]
            if state["position"] and state["stream"]!=ctx["stream"]:
                raise ValueError("Account or symbol changed with paper position")
            if ctx["stream"]!="example" and not stamp<=time.time()<stamp+60:
                raise ValueError("Expired snapshot")
            events=advance(state,History(ctx["data"],stamp),stamp,overlay,result)
            packet=result["council"] if stamp%300==0 and not state["position"] and state.get("blocked")!=stamp else None
            state.update(stream=ctx["stream"],status=result["status"],flags=result["flags"],
                         symbol=result["symbol"],account_type=result["account_type"],
                         snapshot=result["council"]["snapshot"],estimate=result["estimate"])
        if events:
            state["last_events"]=events
        state.update(execution=False,updated_utc=time.strftime("%Y-%m-%d %H:%M:%S",time.gmtime()))
        record={k:v for k,v in public().items() if k not in ("updated_utc","last_events","journal")}
        signature=council.digest(record)
        if events or signature!=state.get("signature"):
            state["journal"]=save(db,"supervisor",state.get("symbol","XAU"),
                                  dict(record,events=events,review=result["council"] if result else None,
                                       recorded=state["updated_utc"]))["id"]
            state["signature"]=signature
        db.execute("INSERT OR REPLACE INTO supervisor VALUES (1,?)",(encode(state),))
        db.commit()
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT body FROM supervisor WHERE id=1").fetchone()[0]==encode(state):
            publish(path.parent,public(),packet)
        return public()


def cycle(args,path):
    if args.example:
        data,stamp=intelligence.example()
        overlay=macro.sample(stamp)
        report=overlay.apply(intelligence.analyze(data,stamp))
        report.update(decision=decide(report,data["M1"][-1]),cost_per_oz=.10,macro_source="SYNTHETIC")
        packet=council.review(report,"SYNTHETIC")
        result=dict(status="HOLD",flags=packet["chief"]["blockers"],symbol="XAUUSD",
                    account_type="example",estimate=None,council=packet)
        ctx=dict(data=data,stamp=stamp,stream="example")
    else:
        import MetaTrader5 as api
        overlay=macro.load(args.macro)
        inbox=path.parent/"inbox"
        inbox.mkdir(exist_ok=True,parents=True)
        ctx={}
        if not api.initialize():
            raise RuntimeError("MT5 unavailable")
        try:
            if args.reviewer:
                result=broker.inspect(api,args.mt5,args.expect,overlay,context=ctx)
                def refresh(fresh,first,second):
                    return broker.inspect(api,args.mt5,args.expect,macro.load(args.macro),
                                          first,second,context=fresh)
                result=reviewers.run(path,args.reviewer,ctx,result,refresh,
                                     lambda:update(path,"status")["stopped"])
            else:
                result=broker.inspect(api,args.mt5,args.expect,overlay,context=ctx,inbox=inbox)
        finally:
            api.shutdown()
    return update(path,"tick",ctx,result,overlay)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--example",action="store_true")
    mode.add_argument("--mt5",metavar="SYMBOL")
    for key in ("stop","resume","status"):
        mode.add_argument("--"+key,action="store_const",dest="action",const=key)
    cli.add_argument("--expect",choices=["demo","real"])
    cli.add_argument("--macro")
    cli.add_argument("--reviewer",help="OpenClaw agent ID for isolated paper reviews")
    cli.add_argument("--watch",action="store_true")
    args=cli.parse_args()
    if args.mt5 and not (args.expect and args.macro) or (args.watch or args.reviewer) and not args.mt5:
        cli.error("--mt5 requires --expect and --macro. Only MT5 supports --watch")
    path=DEFAULT.parent/"example"/DEFAULT.name if args.example else DEFAULT
    if args.action:
        print(encode(update(path,args.action)))
        return
    while True:
        view=update(path,"status")
        if not view["stopped"]:
            try:
                view=cycle(args,path)
            except Exception as exc:
                view=update(path,"tick",error=type(exc).__name__+": "+str(exc)[:200])
                print(encode(view),flush=True)
                raise SystemExit(1)
        print(encode(view),flush=True)
        if view["stopped"] or not args.watch:
            return
        time.sleep(10)


if __name__=="__main__":
    main()
