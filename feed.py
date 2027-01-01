"""Collect only existing MT5 data. No web feed, subscriptions or credentials."""
import argparse
import json
import math
import tempfile
import time
from pathlib import Path
from broker import identity
from council import digest
from learning import DEFAULT, encode
from macro import Overlay

OUTPUT=DEFAULT.parent/"mt5-macro.json"


def collect(api,symbols,path=OUTPUT,clock=time.time):
    initial,_=identity(api)
    folder=Path(api.terminal_info().data_path)/"MQL5"/"Files"
    source=folder/"XauCalendar.json"
    data=dict(calendar=[],dxy=[],us10y=[],provider="MT5",symbols=symbols,stream=digest(initial))
    if path.exists():
        old=json.loads(path.read_text(encoding="utf8"))
        if any(old.get(k)!=data[k] for k in ("provider","symbols","stream")):
            raise ValueError("Different account or symbol configuration. Archive old feed first.")
        Overlay(old)
        data=old
    if source.is_file():
        snapshot=json.loads(source.read_text(encoding="utf8"))
        if (snapshot["known"]>clock() or snapshot["until"]!=snapshot["known"]+3000
                or not isinstance(snapshot["events"],list)):
            raise ValueError("Invalid MT5 calendar")
        if not data["calendar"] or snapshot["known"]>data["calendar"][-1]["published"]:
            published=snapshot["known"]
            received=math.ceil(clock())
            if received<snapshot["until"]:
                data["calendar"].append(dict(snapshot,known=received,published=published))
    if symbols["dxy"] and symbols["dxy"]==symbols["us10y"]:
        raise ValueError("DXY and 10Y yield must differ")
    missing=[]
    for name,symbol in symbols.items():
        tick=api.symbol_info_tick(symbol) if symbol else None
        known=math.ceil(clock())
        if (not tick or not 0<=known-tick.time<=900 or not math.isfinite(tick.bid)
                or tick.bid<=0 or (data[name] and tick.time<data[name][-1]["observed"])):
            missing.append(name)
            continue
        if not data[name] or known>data[name][-1]["known"]:
            data[name].append(dict(observed=tick.time,known=known,value=tick.bid))
    if identity(api)[0]!=initial:
        raise RuntimeError("Account changed during collection")
    now=math.ceil(clock())
    for k in ("calendar","us10y","dxy"):
        data[k]=[r for r in data[k] if r["known"]>=now-172800]
    report=Overlay(data).report(now)
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        file=Path(tmp)/"data"
        file.write_text(encode(data),encoding="utf8")
        file.replace(path)
    return dict(known=now,missing_symbols=missing,flags=report["flags"],bias=report["bias"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch",action="store_true")
    parser.add_argument("--dxy")
    parser.add_argument("--us10y")
    args=parser.parse_args()
    import MetaTrader5 as api
    while True:
        try:
            if not api.initialize():
                raise RuntimeError("MT5 unavailable")
            print(encode(collect(api,dict(dxy=args.dxy,us10y=args.us10y))),flush=True)
        except Exception as exc:
            print("Feed unavailable:",type(exc).__name__,str(exc),flush=True)
            if not args.watch:
                raise SystemExit(1)
        finally:
            api.shutdown()
        if not args.watch:
            break
        time.sleep(120)
