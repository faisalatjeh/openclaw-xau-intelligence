"""Read-only MT5 check for a fixed BTCUSD volume. No orders or account switches."""
import argparse
from decimal import Decimal
import json
import math
from feed import connect, quotes

LOTS=0.06


def valid_volume(low, high, step):
    if not all(0<x<math.inf for x in (low,high,step)):
        return False
    return low<=LOTS<=high and Decimal(str(LOTS))%Decimal(str(step))==0


def inspect(symbol,expected):
    api,server,point=connect(symbol)
    try:
        account=api.account_info()
        if not account or account.login<=0 or account.server!=server:
            raise RuntimeError("Account unavailable")
        mode={0:"demo",2:"real"}.get(account.trade_mode)
        if mode!=expected or mode is None:
            raise RuntimeError("Wrong account mode. Check selected terminal.")
        tick=quotes(api,symbol,server)
        spec=api.symbol_info(symbol)
        if not spec or spec.point!=point:
            raise RuntimeError("Symbol changed")
        flags=[]
        if not valid_volume(spec.volume_min,spec.volume_max,spec.volume_step):
            flags.append("invalid_volume")
        if spec.trade_mode!=4:
            flags.append("restricted_symbol")
        estimates={}
        if not flags:
            for side,action,price in (("BUY",api.ORDER_TYPE_BUY,tick.ask),("SELL",api.ORDER_TYPE_SELL,tick.bid)):
                margin=api.order_calc_margin(action,symbol,LOTS,price)
                if margin is None or not 0<margin<math.inf:
                    flags.append(side+"_unknown_margin")
                elif not margin<=account.margin_free:
                    flags.append(side+"_insufficient_margin")
                else:
                    estimates[side]=margin
        final=api.account_info()
        if not final or (account.login,server,account.trade_mode)!=(final.login,final.server,final.trade_mode):
            raise RuntimeError("Account changed. Discard estimates.")
        return dict(symbol=symbol,mode=mode,lots=LOTS,min_lots=spec.volume_min,
                    max_lots=spec.volume_max,step=spec.volume_step,
                    currency=account.currency,estimated_margin=estimates,flags=flags,
                    status="HOLD" if flags else "VOLUME_MARGIN_CHECK_ONLY",
                    execution_allowed=False)
    finally:
        api.shutdown()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expect",choices=["demo","real"],required=True)
    p.add_argument("--symbol",default="BTCUSD")
    args=p.parse_args()
    try:
        print(json.dumps(inspect(args.symbol,args.expect),indent=2,allow_nan=False))
    except (ValueError,RuntimeError,TypeError) as exc:
        p.error(str(exc))
