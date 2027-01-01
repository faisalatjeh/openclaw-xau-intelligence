"""As-of NFP model. Learn the error of a frozen calendar forecast."""
import json
import statistics

NFP="nonfarm-payrolls"
# Direction relative to labor strength, maximum age in days.
LEADS={"adp-nonfarm-employment-change":(1,35),"initial-jobless-claims":(-1,10),
       "jolts-job-openings":(1,45),"ism-manufacturing-employment":(1,35),
       "ism-non-manufacturing-employment":(1,35)}
WINDOWS=(86400,14400,3600,900,300)
MIN_HISTORY=24


def setup(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS labor_seen(symbol TEXT,at INTEGER,code TEXT,known INTEGER,
        actual REAL,previous REAL,PRIMARY KEY(symbol,at,code));
    CREATE TABLE IF NOT EXISTS nfp_runs(symbol TEXT,at INTEGER,lead INTEGER,known INTEGER,
        payload TEXT,actual REAL,received INTEGER,PRIMARY KEY(symbol,at,lead));
    """)


def remember(db,symbol,at,stamp,code,row):
    if code in LEADS and row["actual"] is not None and at<=stamp:
        db.execute("INSERT OR IGNORE INTO labor_seen VALUES(?,?,?,?,?,?)",
                   (symbol,at,code,stamp,row["actual"],row["previous"]))


def indicators(db,symbol,cutoff):
    result={}
    for code,(sign,days) in LEADS.items():
        row=db.execute("""SELECT at,known,actual,previous FROM labor_seen WHERE symbol=? AND code=?
            AND at>? AND at<=? AND known<=? ORDER BY at DESC LIMIT 1""",
            (symbol,code,cutoff-days*86400,cutoff,cutoff)).fetchone()
        if row:
            at,known,a,p=row
            score=None if p is None else sign*((a>p)-(a<p))
            result[code]=dict(at=at,known=known,actual=a,previous=p,strength=score)
    return result


def reading(signals):
    up=[k for k,v in signals.items() if v["strength"]==1]
    down=[k for k,v in signals.items() if v["strength"]==-1]
    usable=[k for k,v in signals.items() if v["strength"] is not None]
    status="DATA_KURANG" if len(usable)<3 else (
        "CAMPURAN" if up and down else "MENGUAT" if up else "MELEMAH" if down else "DATAR")
    return dict(labor_context=status,stronger=up,weaker=down,
                unavailable=sorted(set(LEADS)-set(usable)))


def metrics(rows):
    pairs=[(p["estimate"],p["forecast"],a) for p,a in rows if p["estimate"] is not None]
    if not pairs:
        return dict(n=0,model_mae=None,calendar_mae=None,beats_calendar=None)
    model=statistics.mean(abs(m-a) for m,f,a in pairs)
    base=statistics.mean(abs(f-a) for m,f,a in pairs)
    return dict(n=len(pairs),model_mae=round(model,6),calendar_mae=round(base,6),
                beats_calendar=model<base,
                direction_hits=sum((m-f)*(a-f)>0 for m,f,a in pairs))


def predict(forecast,signals,rows):
    # Nearest neighbors on signed movements. No cross-series addition of raw units.
    x={k:v["strength"] for k,v in signals.items() if v["strength"] is not None}
    distances=[]
    for record,actual in rows:
        y={k:v["strength"] for k,v in record["signals"].items() if v["strength"] is not None}
        common=x.keys() & y.keys()
        if len(common)>=3:
            distance=(sum(abs(x[k]-y[k]) for k in common)+len(x.keys() ^ y.keys()))/len(x.keys() | y.keys())
            distances.append((distance,actual-record["forecast"]))
    out=dict(forecast=forecast,signals=signals,comparable=len(distances),estimate=None,
             validation=metrics(rows),status="DATA_KURANG",gold_hypothesis=None)
    if len(distances)<MIN_HISTORY:
        return out
    # Include every tie at the ninth neighbor. No selection by outcome.
    limit=sorted(d for d,_ in distances)[8]
    errors=[e for d,e in distances if d<=limit]
    correction=statistics.median(errors)
    estimate=round(forecast+correction,6)
    out.update(estimate=estimate,neighbors=len(errors),status="EKSPERIMENTAL",
               relative="ATAS" if estimate>forecast else "BAWAH" if estimate<forecast else "SESUAI")
    audit=out["validation"]
    if audit["n"]>=12 and audit["beats_calendar"] and estimate!=forecast:
        out.update(status="HIPOTESIS_NFP",gold_hypothesis="TURUN" if estimate>forecast else "NAIK")
    return out


def prior(db,symbol,lead,cutoff):
    return [(json.loads(p),a) for p,a in db.execute("""SELECT payload,actual FROM nfp_runs
        WHERE symbol=? AND lead=? AND received<? AND at<? AND actual IS NOT NULL ORDER BY at""",
        (symbol,lead,cutoff,cutoff))]


def observe(db,symbol,at,stamp,row,early=False,now=None):
    if early:
        return dict(status="TANPA_SNAPSHOT_VALID")
    if stamp<at and row["forecast"] is not None:
        for lead in WINDOWS:
            # Last available sample in the minute BEFORE each cutoff.
            if 0<=at-lead-stamp<60 and (now is None or now<=at-lead):
                payload=predict(row["forecast"],indicators(db,symbol,stamp),prior(db,symbol,lead,stamp))
                db.execute("""INSERT INTO nfp_runs VALUES(?,?,?,?,?,NULL,NULL)
                    ON CONFLICT(symbol,at,lead) DO UPDATE SET known=excluded.known,payload=excluded.payload
                    WHERE nfp_runs.known<excluded.known AND nfp_runs.received IS NULL""",
                    (symbol,at,lead,stamp,json.dumps(payload)))
    if at<=stamp<=at+120 and row["actual"] is not None:
        db.execute("""UPDATE nfp_runs SET actual=?,received=?
            WHERE symbol=? AND at=? AND received IS NULL""",(row["actual"],stamp,symbol,at))
    runs=[]
    for lead,known,raw,a,received in db.execute("""SELECT lead,known,payload,actual,received
        FROM nfp_runs WHERE symbol=? AND at=? AND known<=? ORDER BY lead DESC""",(symbol,at,stamp)):
        record=json.loads(raw)
        record.update(lead_minutes=lead//60,known=known)
        if received is not None and received<=stamp:
            record.update(first_actual=a,received=received,calendar_error=round(a-record["forecast"],6))
            if record["estimate"] is not None:
                record["model_error"]=round(a-record["estimate"],6)
        runs.append(record)
    available=indicators(db,symbol,stamp) if stamp<at else {}
    return dict(status="ARSIP" if stamp>=at else "PRA_RILIS",snapshots=runs,
                available=available,reading=reading(available) if stamp<at else None)


def gold_results(db,symbol,lead):
    # Score only hypotheses frozen before the release, including neutral outcomes.
    counts={key:dict(n=0,hits=0,flat=0) for key in ("60","300","900")}
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='events'").fetchone():
        return counts
    pairs=db.execute("""SELECT n.payload,e.state FROM nfp_runs n JOIN events e
        ON n.at=e.at AND n.symbol=e.symbol WHERE n.symbol=? AND n.lead=?""",(symbol,lead))
    for payload,state in pairs:
        predicted=json.loads(payload)["gold_hypothesis"]
        if not predicted:
            continue
        for key,move in json.loads(state)["moves"].items():
            metric=counts[key]
            metric["n"]+=1
            metric["hits"]+=int(predicted==move["direction"])
            metric["flat"]+=int(move["direction"]=="NETRAL")
    return counts


def audit(db):
    result=[]
    for symbol,lead in db.execute("SELECT DISTINCT symbol,lead FROM nfp_runs ORDER BY symbol,lead DESC"):
        rows=prior(db,symbol,lead,2**62)
        result.append(dict(symbol=symbol,lead_minutes=lead//60,settled=len(rows),gold_seconds=gold_results(db,symbol,lead),**metrics(rows)))
    return result
