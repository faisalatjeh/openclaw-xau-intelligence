"""Point-in-time macro overlays. All clocks are Unix UTC seconds."""
import json
import math
from bisect import bisect_right

EVENTS={"CPI","NFP","PCE","FOMC","FOMC_PRESS","USD_HIGH"}
BEFORE=30*60
AFTER=15*60


def stamp(x):
    if type(x) is not int or x<=0:
        raise ValueError("Expected positive integer UTC seconds")
    return x


def has_missing(flags):
    return any(k.endswith(("_missing_or_stale","calendar_unavailable","calendar_coverage"))
               for k in flags)


class Series:
    """Every publication is a new observation or a revision of an existing one."""
    def __init__(self,rows,key):
        self.times=[]
        self.levels=[]
        for r in rows:
            observed,known=stamp(r["observed"]),stamp(r["known"])
            value=r["value"]
            if (type(value) not in (int,float) or not math.isfinite(value)
                    or (key=="dxy" and value<=0) or known<observed):
                raise ValueError("Invalid "+key+" quote")
            if self.times and (known<=self.times[-1] or observed<self.levels[-1][0]):
                raise ValueError("Sort by publication time and use current series only")
            self.times.append(known)
            self.levels.append((observed,value))

    def point(self,t):
        i=bisect_right(self.times,t)-1
        if i<0:
            return None
        observed,value=self.levels[i]
        if t-observed>900:
            return None
        return dict(observed=observed,known=self.times[i],value=value)


class Overlay:
    def __init__(self,data):
        self.stream=data.get("stream")
        self.series={k:Series(data[k],k) for k in ("dxy","us10y")}
        self.times=[]
        self.snapshots=[]
        for snapshot in data["calendar"]:
            known,until=stamp(snapshot["known"]),stamp(snapshot["until"])
            if until<=known or (self.times and known<=self.times[-1]):
                raise ValueError("Invalid calendar publication order or horizon")
            events=[]
            for e in snapshot["events"]:
                if e["type"] not in EVENTS:
                    raise ValueError("Unknown USD release")
                events.append((stamp(e["at"]),e["type"]))
            self.times.append(known)
            self.snapshots.append((until,sorted(set(events))))

    def report(self,t,frames=None):
        flags=[]
        matches=[]
        i=bisect_right(self.times,t)-1
        horizon=None
        next_event=None
        if i<0:
            flags.append("calendar_unavailable")
        else:
            horizon,events=self.snapshots[i]
            if horizon<t+BEFORE:
                flags.append("calendar_coverage")
            for at,kind in events:
                if at>horizon:
                    continue
                if at>t and next_event is None:
                    next_event=dict(at=at,type=kind)
                age=t-at
                if -BEFORE<=age<AFTER:
                    label="before" if age<0 else "after"
                    flags.append(kind+"_"+label)
                    matches.append(dict(type=kind,at=at,phase=label))
                elif AFTER<=age<3600:
                    matches.append(dict(type=kind,at=at,phase="recheck"))
        points={}
        for k,s in self.series.items():
            now,prior=s.point(t),s.point(t-3600)
            points[k]=dict(current=now,hour_ago=prior)
            if not now or not prior:
                flags.append(k+"_missing_or_stale")
        bias="UNKNOWN"
        if all(v["current"] and v["hour_ago"] for v in points.values()):
            dx,us=points["dxy"],points["us10y"]
            pct=(dx["current"]["value"]/dx["hour_ago"]["value"]-1)*100
            bp=(us["current"]["value"]-us["hour_ago"]["value"])*100
            dx["change_pct"]=round(pct,6)
            us["change_bp"]=round(bp,6)
            bias="NEUTRAL"
            if dx["change_pct"]>=.10 and us["change_bp"]>=2:
                bias="SELL"
            elif dx["change_pct"]<=-.10 and us["change_bp"]<=-2:
                bias="BUY"
        if frames is not None and any(m["phase"]=="recheck" for m in matches):
            for key in ("M1","M5"):
                f=frames.get(key,{})
                if (f.get("status")!="OK" or f.get("regime")=="SHOCK" or
                        f.get("range_ratio",math.inf)>1.3 or f.get("spread_ratio",math.inf)>.20):
                    flags.append("post_news_"+key)
        return dict(asof=t,calendar_known=self.times[i] if i>=0 else None,
                    coverage_until=horizon,events=matches,next_event=next_event,
                    quotes=points,bias=bias,flags=flags)

    def apply(self,market):
        news=self.report(market["asof_utc"],market["frames"])
        flags=market["flags"]+["macro."+f for f in news["flags"]]
        return dict(market,macro=news,flags=flags,status="WAIT" if flags else market["status"])

    def cancel(self,p,t):
        if "fill" in p:
            return False
        news=self.report(t)
        return bool(news["flags"]) or news["bias"] not in ("NEUTRAL",p["side"])


def load(path):
    with open(path,encoding="utf-8-sig") as f:
        return Overlay(json.load(f))


def sample(end):
    start=end-41*86400
    data={"calendar":[dict(known=start,until=end+3600,events=[
        dict(type=k,at=end-offset) for k,offset in
        (("CPI",6*86400),("NFP",4*86400),("PCE",86400),("FOMC",600))])]}
    for k,base,delta in (("dxy",100,.2),("us10y",4,.04)):
        data[k]=[dict(observed=t,known=t,value=base+delta*math.sin((t-start)/4500))
                 for t in range(start,end+1,600)]
    return Overlay(data)
