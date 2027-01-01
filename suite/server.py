"""Read-only local dashboard for the three isolated skills."""
import argparse
import diagnostics
import json
import math
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = Path.home()/".openclaw"/"skills"
NEWS = Path.home()/".xau-news"/"monitor"
STATE = {"status":"Connecting", "asof":0}


def identity(account):
    return account.login, account.server, account.trade_mode


def market(api, symbol, now):
    tick = api.symbol_info_tick(symbol)
    if not tick or not (0 < tick.bid <= tick.ask < math.inf and -2 <= now-tick.time <= 45):
        return dict(symbol=symbol, status="Missing or stale quote")
    bars = api.copy_rates_from_pos(symbol, api.TIMEFRAME_M15, 1, 72)
    points = [] if bars is None else [[int(b["time"])]+[float(b[k]) for k in
              ("open","high","low","close")] for b in bars]
    return dict(symbol=symbol, status="OK", tick=tick.time, bid=tick.bid,
                spread=tick.ask-tick.bid, bars=points)


def snapshot(api, symbols, now):
    a = api.account_info()
    terminal = api.terminal_info()
    if not a or not terminal or not terminal.connected or "exness" not in a.server.lower():
        raise RuntimeError("Exness terminal offline")
    pos = api.positions_get()
    deals = api.history_deals_get(datetime.fromtimestamp(now-86400, timezone.utc),
                                  datetime.fromtimestamp(now, timezone.utc))
    pnl = None
    if deals is not None:
        pnl = {}
        for d in deals:
            if d.type in (api.DEAL_TYPE_BUY, api.DEAL_TYPE_SELL) and now-86400 <= d.time <= now:
                pnl[d.symbol] = pnl.get(d.symbol,0)+d.profit+d.swap+d.commission+d.fee
    markets = [market(api,s,now) for s in symbols]
    end = api.account_info()
    if not end or identity(end)!=identity(a) or not api.terminal_info().connected:
        raise RuntimeError("Account changed")
    positions = None if pos is None else [dict(symbol=p.symbol, side="Buy" if p.type==0 else "Sell",
        lot=p.volume, entry=p.price_open, sl=p.sl, tp=p.tp, profit=p.profit) for p in pos]
    result = dict(status="Connected", asof=now, markets=markets, pnl=pnl, positions=positions,
                  balance=a.balance, equity=a.equity, floating=a.profit, free=a.margin_free,
                  currency=a.currency, mode={0:"Demo",1:"Contest",2:"Real"}.get(a.trade_mode,"Unknown"))
    return result, identity(a), Path(terminal.data_path)/"MQL5"/"Files"/"XauNews.txt"


def run(skill, *args):
    return subprocess.check_output([sys.executable,*args],cwd=SKILLS/skill,timeout=55,
                                   stderr=subprocess.DEVNULL,encoding="utf8")


def review(i, symbol):
    if i:
        raw = json.loads(run("openclaw-xau-intelligence","intelligence.py","--mt5",symbol,"--council"))
        frames = raw["frames"]
    else:
        raw = json.loads(run("openclaw-btc-mt5","btc.py","--mt5",symbol,"--council"))
        frames = raw["market"]["frames"]
    chief = raw["council"]["chief"]
    return dict(side=chief["side" if i else "paper_side"], blockers=chief.get("blockers",[])[:6],
                frames={k:v.get("bias" if i else "trend","N/A") for k,v in frames.items()})


def calendar(data, symbol, now):
    if data.get("execution") is not False or not data["observer"].startswith("OK"):
        raise ValueError("No observer")
    rows=[]
    for r in data["upcoming"]+data["released"]:
        if r["symbol"]!=symbol or not 0<=now-r["seen"]<=45:
            continue
        when=int(datetime.fromisoformat(r["utc"]).timestamp())
        info=r.get("panel",{})
        for item in r["items"]:
            rows.append(dict(seen=r["seen"],at=when,code=item["code"], forecast=item.get("forecast"),
                previous=item.get("previous"),actual=item.get("actual") if now>=when else None,
                verdict={"TUNGGU":"WAIT","CAMPURAN":"MIXED"}.get(info.get("verdict"),info.get("verdict","WAIT")),
                mode=info.get("mode","")))
    return sorted(rows,key=lambda r:(r["at"]<now,abs(r["at"]-now)))


def observer(wire, symbol, external):
    if not external:
        if not wire.is_file():
            return None
        run("xau-news","monitor.py","--file",str(wire),"--offline")
    now=int(time.time())
    path=NEWS/(datetime.fromtimestamp(now,timezone.utc).date().isoformat()+".json")
    data=json.loads(path.read_text(encoding="utf8"))
    if not 0<=now-datetime.fromisoformat(data["generated"]).timestamp()<=45:
        return None
    return calendar(data,symbol,now)


def collect(api, args):
    global STATE
    from concurrent.futures import ThreadPoolExecutor
    jobs, cache, due = {}, {}, {}
    previous=None
    symbols=[args.btc,args.xau]
    with ThreadPoolExecutor(max_workers=3) as pool:
        while True:
            try:
                if not api.initialize(timeout=10000):
                    raise RuntimeError("Terminal not available")
                now=int(time.time())
                result,key,wire=snapshot(api,symbols,now)
                if args.btc=="BTCUSD":
                    try:
                        account=api.account_info()
                        if identity(account)!=key:
                            raise RuntimeError("Account changed")
                        result["checks"]=diagnostics.inspect_demo(api,account,wire,now)
                    except Exception:
                        result["checks"]=None
                    if identity(api.account_info())!=key:
                        raise RuntimeError("Account changed")
                if key!=previous:
                    cache.clear()
                    due.clear()
                    previous=key
                for i in range(3):
                    if i in jobs and jobs[i][0].done():
                        task,owner,started=jobs.pop(i)
                        if owner==key:
                            try:
                                cache[i]=(started,task.result())
                            except Exception as exc:
                                cache.pop(i,None)
                                print("Module",i,type(exc).__name__,flush=True)
                    if i not in jobs and now>=due.get(i,0):
                        task=(pool.submit(observer,wire,args.xau,args.external_news) if i==2
                              else pool.submit(review,i,symbols[i]))
                        jobs[i]=(task,key,now)
                        due[i]=now+(10 if i==2 else 60)
                    if i in cache and 0<=now-cache[i][0]<(35 if i==2 else 85):
                        if i==2:
                            events=cache[i][1]
                            if events is not None and all(0<=now-e["seen"]<=45 for e in events):
                                result["news"]=events
                        elif result["markets"][i]["status"]=="OK":
                            result["markets"][i]["review"]=cache[i][1]
                json.dumps(result,allow_nan=False)
                STATE=result
            except Exception as exc:
                STATE=dict(status="Check Exness MT5 connection",asof=int(time.time()))
                cache.clear()
                print(type(exc).__name__,flush=True)
                api.shutdown()
            time.sleep(3)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host")!="127.0.0.1:"+str(self.server.server_port):
            return self.send_error(403)
        if self.path=="/":
            body=(HERE/"index.html").read_bytes()
            mime="text/html"
        elif self.path=="/snapshot":
            body=json.dumps(STATE,allow_nan=False).encode()
            mime="application/json"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self,*args):
        pass


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--btc",default="BTCUSD")
    p.add_argument("--xau",default="XAUUSD")
    p.add_argument("--external-news",action="store_true")
    p.add_argument("--no-browser",action="store_true")
    p.add_argument("--port",type=int,choices=(8787,8788),default=8787)
    args=p.parse_args()
    if not args.btc.startswith("BTCUSD") or not args.xau.startswith("XAUUSD"):
        p.error("Use exact BTCUSD and XAUUSD Market Watch symbols")
    import MetaTrader5 as mt5
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as http:
        threading.Thread(target=collect,args=(mt5,args),daemon=True).start()
        url=f"http://127.0.0.1:{args.port}/"
        print(url,"Read only. Ctrl+C to stop.")
        if not args.no_browser:
            webbrowser.open(url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
