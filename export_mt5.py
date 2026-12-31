"""Export completed XAUUSD bid bars without order or login commands."""
import argparse
import csv
import math
import time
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


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--symbol",default="XAUUSD")
    p.add_argument("--count",type=int,default=10000)
    p.add_argument("--out",required=True)
    args=p.parse_args()
    if not 667<=args.count<=100000:
        p.error("Use 667 to 100000 bars")
    import MetaTrader5 as mt
    if not mt.initialize():
        p.error("MT5 unavailable")
    try:
        candles=collect(mt,args.symbol,args.count)
    finally:
        mt.shutdown()
    with open(args.out,"x",newline="",encoding="utf8") as f:
        writer=csv.writer(f)
        writer.writerow("time open high low close spread".split())
        writer.writerows((c.ts,c.o,c.h,c.l,c.c,c.spread) for c in candles)
    print(len(candles),"closed M5 bars. Last close UTC",time.strftime("%Y-%m-%d %H:%M",time.gmtime(candles[-1].ts+300)))
