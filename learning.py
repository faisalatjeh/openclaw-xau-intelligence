"""Local research journal and out-of-sample diagnostics. No parameter changes."""
import argparse
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from statistics import mean

from council import ROLES, digest
from management import MODES, stats, study

DEFAULT=Path.home()/".openclaw-xau-intelligence"/"journal.sqlite3"


def encode(data):
    return json.dumps(data,sort_keys=True,allow_nan=False,separators=(",",":"))


def connect(path):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=10)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS reports (
            id TEXT PRIMARY KEY, kind TEXT, source TEXT, evidence TEXT,
            created TEXT DEFAULT CURRENT_TIMESTAMP, payload TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS by_evidence ON reports(evidence);
        CREATE TABLE IF NOT EXISTS decisions (
            run TEXT, phase TEXT, stamp INTEGER, payload TEXT NOT NULL,
            PRIMARY KEY(run,stamp));
    """)
    return db


def evidence(output):
    return digest({k:v for k,v in output.items() if k not in ("council","macro_source","journal")})


def save(db,kind,source,payload,signature=None,logs=None):
    key=digest([kind,source,payload,logs])
    inserted=db.execute("INSERT OR IGNORE INTO reports(id,kind,source,evidence,payload) VALUES(?,?,?,?,?)",
                        (key,kind,source,signature,encode(payload))).rowcount
    if inserted and logs:
        db.executemany("INSERT INTO decisions VALUES(?,?,?,?)",
                       ((key,part,row["at"],encode(row)) for part,rows in logs.items() for row in rows))
    return dict(id=key,cached=not inserted)


def remember(output,source,path=DEFAULT):
    kind="council" if "council" in output else "decision"
    with closing(connect(path)) as db, db:
        return save(db,kind,source,output,evidence(output))


def diagnostics(rows):
    groups=defaultdict(list)
    losses=Counter()
    values=[]
    for row in rows:
        if row["state"]!="MATCHED":
            continue
        outcome=row["exits"]["fixed"]
        net=outcome["net_r"]
        groups[row["session"]].append(net)
        values.append(net)
        if net<0:
            losses[(row["plan"]["profile"],row["side"],row["session"],outcome["reason"])]+=1
    drift=dict(status="INSUFFICIENT")
    if len(values)>=20:
        a,b=mean(values[-20:-10]),mean(values[-10:])
        drift=dict(previous=round(a,5),recent=round(b,5),
                   status="DECLINE" if b<0 and a-b>=.25 else "NO_ALERT")
    return dict(states=Counter(r["state"] for r in rows),sessions_r={k:stats(v) for k,v in groups.items()},
                drift=drift,repeated_losses=[dict(profile=k[0],side=k[1],session=k[2],reason=k[3],count=n)
                                            for k,n in losses.most_common() if n>=3])


def propose(early):
    baseline=early["fixed"]
    if baseline["n"]<30:
        return None
    options=[m for m in MODES[1:] if early[m]["net"]>max(0,baseline["net"])
             and early[m]["closed_dd"]<=baseline["closed_dd"]]
    return max(options,key=lambda m:early[m]["net"],default=None)


def retest(report,source):
    idea=propose(report["early"]["exits_r"])
    out=dict(candidate=idea,automatic_change=False,status="NO_CANDIDATE")
    if not idea:
        return out
    later=report["later"]["exits_r"]
    base,alt=later["fixed"],later[idea]
    if source=="SYNTHETIC" or report["flags"] or base["n"]<15:
        status="HOLD"
    elif alt["net"]>max(0,base["net"]) and alt["closed_dd"]<=base["closed_dd"]:
        status="REVIEW_ONLY"
    else:
        status="REJECT"
    return dict(out,status=status,later_fixed=base,later_candidate=alt)


def reviewers(db,rows,source):
    # Match identical evidence only, one finalized council per case.
    votes={role:Counter() for role in ROLES}
    matched=0
    hypothetical=0
    for row in rows:
        if row["state"]!="MATCHED":
            continue
        r=row["exits"]["fixed"]["net_r"]
        records=db.execute("SELECT id,payload FROM reports WHERE kind='council' AND evidence=? AND source=? ORDER BY rowid",
                           (row["evidence"],source))
        for key,raw in records:
            c=json.loads(raw)["council"]
            if any(c["chief"]["missing"].values()):
                continue
            matched+=1
            row["council_id"]=key
            row["hypothetical_only"]=c["chief"]["side"]=="WAIT"
            hypothetical+=int(row["hypothetical_only"])
            for role in ROLES:
                pair=[c[stage][role]["vote"] for stage in ("initial","challenges")]
                if "UNCERTAIN" in pair or r==0:
                    votes[role]["abstain_or_flat"]+=1
                    continue
                passed="VETO" not in pair
                votes[role]["pass" if passed else "veto"]+=1
                votes[role]["aligned" if passed==(r>0) else "opposed"]+=1
            break
    for v in votes.values():
        total=v["aligned"]+v["opposed"]
        v["agreement"]=round(v["aligned"]/total,4) if total else None
    return dict(linked_cases=matched,hypothetical=hypothetical,approved=matched-hypothetical,by_role=votes)


def learn(data,cutoff,cost,overlay,source,path=DEFAULT):
    logs=dict(early=[],later=[])
    report=study(data,cutoff,cost,overlay,logs)
    summary=dict(version="0.7.0",source=source,cutoff=cutoff,split=report["split_utc"],
                 cost=cost,macro_enabled=overlay is not None,execution=False,flags=report["flags"],
                 retest=retest(report,source))
    with closing(connect(path)) as db, db:
        for part,rows in logs.items():
            summary[part]=dict(diagnostics(rows),reviewers=reviewers(db,rows,source),
                               exits_r=report[part]["exits_r"])
        result=save(db,"study",source,summary,logs=logs)
    return dict(summary,journal=result)


def recall(path=DEFAULT,key=None,limit=10,matched=False):
    if matched and not key:
        raise ValueError("--matched requires --id")
    if not 1<=limit<=500:
        raise ValueError("Use limit 1–500")
    if not path.is_file():
        if key:
            raise ValueError("Journal not found")
        return []
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        if key is None:
            return [dict(id=k,kind=t,source=s,created_utc=d) for k,t,s,d in db.execute(
                "SELECT id,kind,source,created FROM reports ORDER BY rowid DESC LIMIT ?",(limit,))]
        record=db.execute("SELECT source,payload FROM reports WHERE id=?",(key,)).fetchone()
        if not record:
            raise ValueError("Unknown journal ID")
        details=db.execute("SELECT phase,payload FROM decisions WHERE run=? ORDER BY stamp DESC",(key,))
        selected=[]
        for part,raw in details:
            row=json.loads(raw)
            if not matched or row["state"]=="MATCHED":
                selected.append(dict(row,phase=part))
            if len(selected)==limit:
                break
        return dict(source=record[0],report=json.loads(record[1]),
                    latest=selected)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id")
    parser.add_argument("--matched",action="store_true")
    parser.add_argument("--limit",type=int,default=10)
    args=parser.parse_args()
    try:
        print(json.dumps(recall(key=args.id,limit=args.limit,matched=args.matched),indent=2))
    except (sqlite3.Error,ValueError) as err:
        parser.error(str(err))
