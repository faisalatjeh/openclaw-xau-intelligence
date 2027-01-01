"""Two rounds of external OpenClaw review. Only paper hypotheses can pass."""
import hashlib
import json
import math
import time

PAIRS=(("scalp","swing"),("intraday","fundamental"),("bull","bear"),("risk","execution"))
PEER={r:p for a,b in PAIRS for r,p in ((a,b),(b,a))}
ROLES=tuple(PEER)
VOTES=("PASS","VETO","UNCERTAIN")


def digest(obj):
    encoded=json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def unique_fields(pairs):
    obj={}
    for key,value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON field")
        obj[key]=value
    return obj


def read_rows(path):
    if path is None:
        return []
    with open(path,"rb") as src:
        raw=src.read(32769)
    if len(raw)>32768:
        raise ValueError("Review file exceeds 32 KiB")
    return json.loads(raw,object_pairs_hook=unique_fields)


def validate(rows,key,second=False):
    fields={"role","vote","evidence","round_id"}
    if second:
        fields.add("peer")
    if not isinstance(rows,list) or len(rows)>len(ROLES):
        raise ValueError("Expected an array of up to eight assessments")
    result={}
    for r in rows:
        if not isinstance(r,dict) or set(r)!=fields:
            raise ValueError("Wrong assessment fields")
        role=r["role"]
        if not isinstance(role,str) or role not in ROLES or role in result:
            raise ValueError("Unknown or repeated role")
        if r["round_id"]!=key:
            raise ValueError("Review is for a different round or snapshot")
        if second and r["peer"]!=PEER[role]:
            raise ValueError("Incorrect peer for challenge")
        if r["vote"] not in VOTES or not isinstance(r["evidence"],str) or not (
                r["evidence"].strip() and len(r["evidence"])<=600):
            raise ValueError("Invalid vote or evidence")
        result[role]=r
    return result


def briefs(report):
    frames=report["frames"]
    decision=report["decision"]
    cases=decision["candidates"]
    result={}
    for name,keys in (("scalp",("M1","M5")),("intraday",("M5","M15","H1")),
                      ("swing",("M15","H1","H4","D1"))):
        result[name]=dict(frames={k:frames[k] for k in keys},
                          candidates=[c for c in cases if c["profile"]==name])
    result["fundamental"]=dict(macro=report.get("macro"),sessions=report["sessions"])
    for role,side in (("bull","BUY"),("bear","SELL")):
        result[role]=dict(candidates=[c for c in cases if c["side"]==side],
                          structure={k:{s:v.get(s) for s in ("bias","event","regime","sweep")}
                                     for k,v in frames.items()})
    result["risk"]=dict(flags=report["flags"],warnings=report["warnings"],
                        blockers=decision["blockers"],cost=report["cost_per_oz"],
                        account_risk_checked=False)
    result["execution"]=dict(m1=frames["M1"],m5=frames["M5"],
                             cost=report["cost_per_oz"],broker_orders=False)
    return result


def gates(report,source,now):
    d=report["decision"]
    blockers=list(report["flags"])+list(d["blockers"])
    if report["status"]!="RESEARCH_ONLY":
        blockers.append("market_not_ready")
    if source=="SYNTHETIC":
        blockers.append("synthetic_only")
    elif source!="HISTORICAL_CSV" and not source.startswith("MT5_XAUUSD"):
        blockers.append("unknown_source")
    stamp=report["asof_utc"]
    if source.startswith("MT5_") and not stamp<=now<stamp+60:
        blockers.append("expired_snapshot")
    macro=report.get("macro")
    if not macro or report["macro_source"]!="USER_FILE":
        blockers.append("macro_required")
    elif macro["flags"] or macro["asof"]!=stamp or macro["bias"] not in ("NEUTRAL",d["side"]):
        blockers.append("macro_block")
    p=d["plan"]
    if not p or d["side"] not in ("BUY","SELL"):
        blockers.append("no_setup")
    else:
        sign=1 if d["side"]=="BUY" else -1
        loss=sign*(p["price"]-p["sl"])
        gain=sign*(p["tp"]-p["price"])
        cost=report["cost_per_oz"]
        if (p not in d["candidates"] or p["blockers"] or p["side"]!=d["side"]
                or p["kind"] not in ("MARKET","LIMIT","STOP")
                or p["created"]!=stamp or p["expires"]<=stamp
                or min(p["price"],p["sl"],p["tp"],p["spread"])<=0
                or not all(math.isfinite(x) for x in (gain,loss,cost))
                or cost<0 or loss<=2*p["spread"] or gain-cost<1.25*(loss+cost)):
            blockers.append("invalid_plan")
    return list(dict.fromkeys(blockers))


def review(report,source,first=None,second=None,now=None):
    key=digest(dict(version="0.6.0",source=source,analysis=report))
    initial=validate([] if first is None else first,key)
    ready=len(initial)==len(ROLES)
    if second is not None and not ready:
        raise ValueError("Complete independent round before challenges")
    challenge_id=digest(dict(snapshot=key,initial=initial)) if ready else None
    responses=validate([] if second is None else second,challenge_id,True)
    blockers=gates(report,source,time.time() if now is None else now)
    missing={}
    for stage,rows in (("initial",initial),("challenge",responses)):
        missing[stage]=[k for k in ROLES if k not in rows]
        if missing[stage]:
            blockers.append(stage+"_incomplete")
        for role,row in rows.items():
            if row["vote"]!="PASS":
                blockers.append(stage+"."+role+"."+row["vote"])
    decision=report["decision"]
    accepted=not blockers
    plan=decision["plan"] if accepted else None
    chief=dict(side=decision["side"] if accepted else "WAIT",plan=plan,
               status="PAPER_REVIEW_ONLY" if accepted else "HOLD",execution=False,
               blockers=blockers,missing=missing,
               invalidate_on=["snapshot_change","expiry","macro_block","setup_invalid",
                              "spread_or_price_rejection"])
    return dict(snapshot=key,challenge_id=challenge_id,briefs=briefs(report),
                initial=initial,challenges=responses,peers=PEER,chief=chief,
                proposed=decision["plan"],source=source,asof_utc=report["asof_utc"],
                mode="EXTERNAL_REVIEWS" if initial else "RULES_ONLY")
