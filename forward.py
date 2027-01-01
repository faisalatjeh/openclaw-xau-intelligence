"""Summarize closed paper outcomes by account type, symbol and profile."""
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from learning import DEFAULT
from management import stats


def summary(path=DEFAULT):
    groups=defaultdict(list)
    if path.is_file():
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            for payload, in db.execute("SELECT payload FROM reports WHERE kind='supervisor' ORDER BY rowid"):
                row=json.loads(payload)
                for event in row["events"]:
                    if len(event)==4 and isinstance(event[2],(float,int)) and "fill" in event[3]:
                        groups[row["account_type"],row["symbol"],event[3]["profile"]].append(event[2])
    return [dict(account_type=a,symbol=s,profile=p,wins=sum(r>0 for r in values),**stats(values))
            for (a,s,p),values in sorted(groups.items())]


if __name__=="__main__":
    print(json.dumps(dict(execution=False,unit="R",closed=summary()),indent=2))
