"""Local versioned journal of paired simulations. No credentials or live trades."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import closing
from collections import Counter
from statistics import mean

from btc import STEP, WARMUP, check
from management import MODES, paired

VERSION = "0.7.0"
DB = Path.home()/".openclaw-btc-mt5"/"research.sqlite"


def diagnose(rows):
    totals = Counter((r["profile"],r["side"]) for r in rows)
    losses = Counter()
    values = []
    for row in rows:
        result = row["exits"]["fixed"]
        values.append(result["net_r"])
        if result["net_r"] < 0:
            losses[(row["profile"],row["side"],result["reason"])] += 1
    repeated = [dict(profile=k[0],side=k[1],exit_reason=k[2],losses=n,group_cases=totals[k[:2]])
                for k,n in losses.most_common() if n>=3]
    drift = dict(status="INSUFFICIENT")
    if len(values)>=20:
        before,after = mean(values[-20:-10]),mean(values[-10:])
        drift = dict(previous_mean_r=round(before,4),recent_mean_r=round(after,4),
                     status="DECLINE" if after<0 and after<=before-.25 else "NO_ALERT")
    return dict(repeated_loss_groups=repeated,drift=drift)


def hypothesis(rows):
    # Select just one exit adjustment on historical evidence. Never fit on test.
    groups = {}
    for row in rows:
        groups.setdefault((row["profile"],row["side"]),[]).append(row)
    options = []
    for key,group in sorted(groups.items()):
        fixed = [r["exits"]["fixed"]["net_r"] for r in group]
        if len(group)<20 or sum(fixed)>=0:
            continue
        for mode in MODES[1:]:
            net = sum(r["exits"][mode]["net_r"] for r in group)
            if net>0:
                options.append(dict(profile=key[0], side=key[1], exit=mode,
                                    training_cases=len(group), gain_r=round(net-sum(fixed),5)))
    return max(options,key=lambda v:v["gain_r"],default=None)


def retest(rows, idea):
    if not idea:
        return dict(status="NO_HYPOTHESIS")
    group = [r for r in rows if (r["profile"],r["side"])==(idea["profile"],idea["side"])]
    def stats(mode):
        total=peak=dd=0
        for r in group:
            total+=r["exits"][mode]["net_r"]
            peak=max(total,peak)
            dd=max(dd,peak-total)
        return dict(net_r=round(total,5),drawdown_r=round(dd,5))
    fixed,alt=stats("fixed"),stats(idea["exit"])
    status="REJECT"
    if len(group)<10:
        status="INSUFFICIENT"
    elif alt["net_r"]>max(0,fixed["net_r"]) and alt["drawdown_r"]<=fixed["drawdown_r"]:
        status="REVIEW_ONLY"
    return dict(status=status,cases=len(group),fixed=fixed,alternative=alt)


def encode(obj):
    return json.dumps(obj,sort_keys=True,allow_nan=False,separators=(",",":"))


def record(bars,source,slip,fee,path=DB):
    check(bars)
    if len(bars)<600:
        raise ValueError("Need at least 600 closed M5 candles")
    meta=dict(version=VERSION,source=source,slip=float(slip),fee=float(fee),
              start=bars[0].time,end=bars[-1].time+STEP,bars=len(bars))
    digest=hashlib.sha256(encode(meta).encode())
    for bar in bars:
        digest.update(encode(vars(bar)).encode())
    key=digest.hexdigest()
    path.parent.mkdir(exist_ok=True,parents=True,mode=0o700)
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("""CREATE TABLE IF NOT EXISTS runs(
            id TEXT PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP, report TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS cases(
            run_id TEXT REFERENCES runs(id), phase TEXT, opened INTEGER, detail TEXT NOT NULL,
            PRIMARY KEY(run_id,opened))""")
        prior=db.execute("SELECT report FROM runs WHERE id=?",(key,)).fetchone()
        if prior:
            return dict(json.loads(prior[0]),cached=True)
        split=WARMUP+int(.7*(len(bars)-WARMUP))
        train,test=[],[]
        a=paired(bars,WARMUP-1,split,slip,fee,train)
        idea=hypothesis(train)
        b=paired(bars,split,len(bars),slip,fee,test)
        flags=[]
        if source=="SYNTHETIC":
            flags.append("synthetic")
        if any(x.spread<=0 for x in bars) or any(y.time-x.time!=STEP for x,y in zip(bars,bars[1:])):
            flags.append("history_quality")
        report=dict(id=key,meta=meta,holdout_from=bars[split].time,
                    training_cases=len(train),holdout_cases=len(test),
                    excluded=a["excluded"]+b["excluded"],diagnosis=diagnose(train+test),
                    hypothesis=idea,retest=retest(test,idea),flags=flags,
                    execution_allowed=False)
        with db:
            inserted=db.execute("INSERT OR IGNORE INTO runs(id,report) VALUES (?,?)",
                                (key,encode(report))).rowcount
            if inserted:
                db.executemany("INSERT INTO cases VALUES (?,?,?,?)",
                               ((key,phase,r["opened"],encode(r)) for phase,rows in
                                (("training",train),("holdout",test)) for r in rows))
        return dict(report,cached=not inserted)


def recall(run=None,path=DB):
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        if not run:
            rows=db.execute("SELECT report FROM runs ORDER BY rowid DESC LIMIT 10")
            return [json.loads(r[0]) for r in rows]
        row=db.execute("SELECT report FROM runs WHERE id=?",(run,)).fetchone()
        if not row:
            raise ValueError("Unknown simulation ID")
        cases=db.execute("SELECT phase,detail FROM cases WHERE run_id=? ORDER BY opened DESC LIMIT 5",(run,))
        return dict(report=json.loads(row[0]),latest_cases=[dict(json.loads(r),phase=p) for p,r in cases])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run")
    try:
        print(json.dumps(recall(parser.parse_args().run),indent=2))
    except (ValueError,sqlite3.Error) as exc:
        parser.error(str(exc))
