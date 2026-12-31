"""Export completed XAUUSD bid bars without order or login commands."""
import argparse
import csv
import math
import time
from pathlib import Path
from xau import Candle, verify


def collect(api,symbol,count,frame=None):
    account=api.account_info()
    spec=api.symbol_info(symbol)
    if not account or 'exness' not in account.server.lower():
        raise ValueError("Expected a connected Exness terminal")
    if (not symbol.startswith("XAUUSD") or "247" in symbol or not spec or
            spec.currency_base!="XAU" or spec.currency_profit!="USD" or
            spec.trade_contract_size!=100 or not 0<spec.point<math.inf):
        raise ValueError("Expected regular XAUUSD with contract size 100")
    data=api.copy_rates_from_pos(symbol,getattr(api,"TIMEFRAME_"+(frame or "M5")),1,count)
    end=api.account_info()
    if not end or (end.server,end.login)!=(account.server,account.login):
        raise ValueError("Terminal account changed")
    if data is None or len(data)!=count:
        raise ValueError("Incomplete M5 history. Check symbol and available history.")
    rows=[Candle(int(b['time']),float(b['open']),float(b['high']),float(b['low']),
                 float(b['close']),float(b['spread'])*spec.point) for b in data]
    if frame is None:
        verify(rows)
    return rows


def write_csv(path,rows):
    with open(path,"x",newline="",encoding="utf8") as f:
        writer=csv.writer(f)
        writer.writerow("time open high low close spread".split())
        writer.writerows((c.ts,c.o,c.h,c.l,c.c,c.spread) for c in rows)


def bundle(api,symbol,count):
    from intelligence import PERIODS, closed
    account=api.account_info()
    stamp=int(time.time())
    if not account or not api.terminal_info().connected:
        raise ValueError("MT5 offline")
    result={}
    for name,seconds in PERIODS.items():
        n=count if name=="M1" else math.ceil(count*60/seconds)+100
        rows=collect(api,symbol,n,name)
        closed(rows,seconds,stamp)
        result[name]=[b for b in rows if b.ts+seconds<=stamp]
    end=api.account_info()
    if not end or (account.login,account.server)!=(end.login,end.server) or not api.terminal_info().connected:
        raise ValueError("MT5 connection changed")
    return result,stamp


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--symbol",default="XAUUSD")
    p.add_argument("--count",type=int,default=10000)
    p.add_argument("--out",required=True)
    p.add_argument("--bundle",action="store_true",help="Write six native timeframes into a new directory")
    args=p.parse_args()
    if not 667<=args.count<=100000:
        p.error("Use 667 to 100000 bars")
    import MetaTrader5 as mt
    if not mt.initialize():
        p.error("MT5 unavailable")
    try:
        if args.bundle:
            frames,stamp=bundle(mt,args.symbol,args.count)
        else:
            candles=collect(mt,args.symbol,args.count)
    finally:
        mt.shutdown()
    if args.bundle:
        folder=Path(args.out)
        folder.mkdir()
        for name,bars in frames.items():
            write_csv(folder/(name+".csv"),bars)
        print("Historical cutoff --asof",stamp)
    else:
        write_csv(args.out,candles)
        print(len(candles),"closed M5 bars. Last close UTC",time.strftime("%Y-%m-%d %H:%M",time.gmtime(candles[-1].ts+300)))
