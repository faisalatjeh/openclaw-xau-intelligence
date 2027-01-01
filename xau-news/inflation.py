"""Monthly US CPI research. No order, network or account access."""
import csv
import math
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median

ROOT=Path(__file__).resolve().parent
ALIASES={"consumer-price-index-mm":"cpi-mm","consumer-price-index-yy":"cpi-yy",
         "consumer-price-index-ex-food-energy-mm":"core-cpi-mm",
         "consumer-price-index-ex-food-energy-yy":"core-cpi-yy","producer-price-index-mm":"ppi-mm"}
LEADS={"ppi-mm":"ppi","average-hourly-earnings-mm":"wages","core-cpi-mm":"prior_core"}
TARGETS={"cpi-mm":"headline","core-cpi-mm":"core"}
BASIC=("prior_core","ppi","wages")
FULL={"headline":BASIC+("shelter","gas","wti"),"core":BASIC+("shelter",)}


def read(name):
    with (ROOT/name).open(encoding="utf8") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def unix(s):
    return int(datetime.strptime(s,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


def archive():
    data=read("inflation.tsv")
    energy=read("energy.tsv")
    result=[]
    if len(energy)!=len(data)+1:
        raise ValueError("Unmatched energy archive")
    for i,r in enumerate(data):
        if r["period"]!=energy[i+1]["period"]:
            raise ValueError("Unmatched periods")
        if not i:
            continue
        cutoff=unix(r["cpi_utc"])-300
        prev=data[i-1]
        if unix(prev["cpi_utc"])>=cutoff:
            raise ValueError("Out-of-order CPI")
        x=dict(prior_core=float(prev["core"]),shelter=float(prev["shelter"]))
        sources={}
        for k,t in (("wages","wage_utc"),("ppi","ppi_utc")):
            available=[v for v in data[:i+1] if unix(v[t])<cutoff]
            last=max(available,key=lambda v:v[t])
            x[k]=float(last[k])
            sources[k]=last[t]
        for k in ("gas","wti"):
            values=[mean(float(energy[j][k+str(n)]) for n in (1,2,3)) for j in (i,i+1)]
            x[k]=(values[1]/values[0]-1)*100
        result.append(dict(period=r["period"],at=unix(r["cpi_utc"]),x=x,sources=sources,
                           headline=float(r["headline"]),core=float(r["core"])))
    return result


def predict(past,x,target,keys):
    # Standardize with training data only. Ridge penalty 5, unpenalized intercept.
    center=[mean(row["x"][k] for row in past) for k in keys]
    scale=[mean((row["x"][k]-m)**2 for row in past)**.5 or 1 for k,m in zip(keys,center)]
    def transform(features):
        return [(features[k]-m)/s for k,m,s in zip(keys,center,scale)]
    design=[transform(r["x"]) for r in past]
    baseline=mean(r[target] for r in past)
    n=len(keys)
    a=[[sum(row[i]*row[j] for row in design)+5*(i==j) for j in range(n)]
       +[sum(row[i]*(r[target]-baseline) for row,r in zip(design,past))] for i in range(n)]
    for i in range(n):
        a[i]=[v/a[i][i] for v in a[i]]
        for j in range(n):
            if i!=j:
                a[j]=[v-a[j][i]*w for v,w in zip(a[j],a[i])]
    return baseline+sum(row[-1]*v for row,v in zip(a,transform(x)))


def score(rows,start,end):
    scores={}
    for target in FULL:
        errors={"median3":[],"basic":[],"expanded":[]}
        for i,r in enumerate(rows):
            if not start<=r["period"]<=end:
                continue
            past=rows[:i]
            errors["median3"].append(abs(median(v[target] for v in past[-3:])-r[target]))
            for label,keys in (("basic",BASIC),("expanded",FULL[target])):
                errors[label].append(abs(predict(past,r["x"],target,keys)-r[target]))
        scores[target]=dict(n=len(errors["basic"]),mae_pp={k:round(mean(v),4) for k,v in errors.items()})
    return scores


def evaluate():
    rows=archive()
    return dict(execution=False,unit="monthly percentage points",
                scores=score(rows,"2023-01","2024-12"),
                holdout_2025_jan_aug=score(rows,"2025-01","2025-08"))


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS cpi_seen(symbol TEXT,at INTEGER,code TEXT,
         known INTEGER,value REAL,PRIMARY KEY(symbol,at,code))""")


def remember(db,symbol,at,stamp,code,row):
    if code in LEADS and at<=stamp and row["actual"] is not None:
        db.execute("INSERT OR IGNORE INTO cpi_seen VALUES(?,?,?,?,?)",(symbol,at,code,stamp,row["actual"]))


def supplementary(extra,at,stamp):
    x={}
    fed=None
    if not extra or extra.get("release_utc")!=at:
        return x,fed
    for k in ("gas","wti","shelter"):
        point=extra.get(k)
        if point and 0<=stamp-point["known"]<=45*86400 and math.isfinite(point["value"]):
            x[k]=point["value"]
    points=extra.get("fed",[])
    if len(points)==2:
        a,b=points
        if (a["meeting"]==b["meeting"] and a["meeting"]>at and
                stamp-7*86400<=a["known"]<b["known"]<=stamp and stamp-b["known"]<=86400
                and all(0<=p["cut_pct"]<=100 for p in points)):
            fed=dict(meeting=a["meeting"],cut_pct=b["cut_pct"],
                     change_pp=round(b["cut_pct"]-a["cut_pct"],3),known=b["known"])
    return x,fed


def observe(db,symbol,at,stamp,now,batch,state,extra):
    if not TARGETS.keys() & batch.keys():
        return None
    if state.get("early"):
        return dict(status="INVALID_EARLY")
    if max(stamp,now)>at-300:
        report=dict(state.get("cpi_locked",dict(status="NO_PRE_RELEASE_SNAPSHOT")))
        if stamp>=at and "targets" in report:
            report["first_seen"]={}
            for code,name in TARGETS.items():
                entry=state["actual"].get(code)
                if entry:
                    target=report["targets"][name]
                    observed=entry[0]
                    report["first_seen"][name]=dict(actual=observed,known=entry[2],
                        error_pp=round(observed-target["estimate"],3),
                        calendar_error_pp=None if target["forecast"] is None else round(observed-target["forecast"],3))
        return report
    x,fed=supplementary(extra,at,stamp)
    times={}
    for code,name in LEADS.items():
        found=db.execute("""SELECT at,value,known FROM cpi_seen WHERE symbol=? AND code=?
            AND at>? AND at<=? AND known<=? ORDER BY at DESC LIMIT 1""",
            (symbol,code,stamp-45*86400,stamp,stamp)).fetchone()
        if found:
            x[name]=found[1]
            times[name]=dict(at=found[0],known=found[2])
    missing=sorted(set(BASIC)-x.keys())
    out=dict(status="DATA_KURANG",asof=stamp,inputs=x,observed=times,missing=missing,
             fed_context=fed,targets={},gold="TUNGGU")
    past=[row for row in archive() if row["at"]<stamp]
    recent=db.execute("""SELECT at,value FROM cpi_seen WHERE symbol=? AND code='core-cpi-mm'
        AND at>? AND at<=? AND known<=? ORDER BY at DESC LIMIT 3""",
        (symbol,stamp-115*86400,stamp,stamp)).fetchall()
    core_ok=len(recent)==3 and all(20*86400<=a[0]-b[0]<=42*86400 for a,b in zip(recent,recent[1:]))
    if not core_ok:
        missing.append("three_core_releases")
    if not missing and len(past)>=12:
        out["status"]="EKSPERIMENTAL"
        for code,target in TARGETS.items():
            forecast=batch.get(code,{}).get("forecast")
            basic=round(predict(past,x,target,BASIC),3)
            expanded=round(predict(past,x,target,FULL[target]),3) if set(FULL[target])<=x.keys() else None
            estimate=basic if target=="headline" else median(v for _,v in recent)
            gap=None if forecast is None else round(estimate-forecast,3)
            out["targets"][target]=dict(model="basic" if target=="headline" else "median3",
                basic=basic,expanded=expanded,
                estimate=estimate,forecast=forecast,gap_pp=gap)
        gaps=[r["gap_pp"] for r in out["targets"].values()]
        if all(v is not None for v in gaps):
            if min(gaps)>=.10:
                out["gold"]="TEKANAN_TURUN"
            elif max(gaps)<=-.10:
                out["gold"]="TEKANAN_NAIK"
            elif min(gaps)<0<max(gaps):
                out["gold"]="CAMPURAN"
    if 300<=at-stamp<360:
        state["cpi_locked"]=out
    return out
