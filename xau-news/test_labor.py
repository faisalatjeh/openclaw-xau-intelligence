import sqlite3
import unittest

import labor
from news import scan


class LaborTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        labor.setup(self.db)
        self.at=1800000000
        self.sym="XAUUSD"

    def wire(self,dt,f=150,a="",extra=""):
        now=self.at+dt
        text=(f"{now};XAUUSD;{now};2000;2001\n"
              f"{self.at};nonfarm-payrolls;{f};140;{a};;1\n"+extra)
        return scan(self.db,text,now)["events"][0]["nfp"]

    def test_context_without_backdating(self):
        extra=f"{self.at-86400};initial-jobless-claims;;220;250;;H\n"
        r=self.wire(-900,extra=extra)
        self.assertFalse(labor.indicators(self.db,self.sym,self.at-901))
        record=r["snapshots"][0]
        self.assertEqual(record["signals"]["initial-jobless-claims"]["strength"],-1)
        self.assertEqual(record["status"],"DATA_KURANG")
        self.assertIsNone(record["estimate"])

    def test_no_future_release(self):
        future=f"{self.at+120};jolts-job-openings;;700;800;;H\n"
        self.assertFalse(self.wire(-300,extra=future)["available"])

    def test_first_seen(self):
        code="initial-jobless-claims"
        for a in (100,200):
            labor.remember(self.db,self.sym,self.at,self.at+10,code,dict(actual=a,previous=120))
        self.assertEqual(labor.indicators(self.db,self.sym,self.at+20)[code]["actual"],100)
        self.assertFalse(labor.indicators(self.db,self.sym,self.at+11*86400))

    def test_distinct_cutoffs(self):
        for dt,f in ((-905,130),(-901,140),(-899,145),(-315,160),(-20,200)):
            self.wire(dt,f)
        self.wire(5,200,180)
        snapshots=self.wire(10,200,220)["snapshots"]
        self.assertEqual([(r["lead_minutes"],r["forecast"],r["first_actual"]) for r in snapshots],
                         [(15,140,180),(5,160,180)])
        self.assertEqual(len(labor.audit(self.db)),2)

    def test_missed_and_late(self):
        self.wire(-240)
        self.assertEqual(self.wire(2,a=100)["snapshots"],[])
        self.assertFalse(labor.audit(self.db))

    def test_late_label(self):
        self.wire(-300)
        self.wire(121,a=100)
        self.assertEqual(labor.audit(self.db)[0]["settled"],0)

    def test_early_actual(self):
        self.assertEqual(self.wire(-300,a=190)["status"],"TANPA_SNAPSHOT_VALID")
        self.assertFalse(labor.audit(self.db))

    def test_walk_forward(self):
        start=self.at-36*30*86400
        for i in range(37):
            at=start+i*30*86400
            for code in list(labor.LEADS)[:3]:
                labor.remember(self.db,self.sym,at-3600,at-3500,code,dict(actual=100,previous=80))
            before=labor.observe(self.db,self.sym,at,at-300,dict(forecast=100,actual=None))
            result=before["snapshots"][0]
            self.assertEqual(result["comparable"],i)
            if i<24:
                self.assertIsNone(result["estimate"])
            else:
                self.assertEqual(result["estimate"],110)
            if i<36:
                self.assertIsNone(result["gold_hypothesis"])
            labor.observe(self.db,self.sym,at,at+1,dict(actual=110))
        self.assertEqual(result["gold_hypothesis"],"TURUN")
        self.assertEqual(result["validation"]["n"],12)
        self.assertEqual(labor.audit(self.db)[0]["n"],13)
        self.assertEqual(len(labor.prior(self.db,self.sym,300,self.at+1)),36)

    def test_delayed_read(self):
        t=self.at-301
        text=f"{t};XAUUSD;{t};2000;2001\n{self.at};nonfarm-payrolls;100;90;;;1"
        report=scan(self.db,text,t+4)
        self.assertFalse(report["events"][0]["nfp"]["snapshots"])

    def test_gold_separate(self):
        import json
        self.wire(-300)
        self.db.execute("UPDATE nfp_runs SET payload=?",(json.dumps(dict(gold_hypothesis="NAIK")),))
        self.db.execute("UPDATE events SET state=?",(json.dumps(dict(moves={
            "60":dict(direction="TURUN"),"300":dict(direction="NAIK")})),))
        result=labor.gold_results(self.db,self.sym,300)
        self.assertEqual(result["60"]["hits"],0)
        self.assertEqual(result["300"]["hits"],1)
        self.assertEqual(result["900"]["n"],0)

    def test_conflicting_context(self):
        x={k:dict(strength=1) for k in labor.LEADS}
        self.assertEqual(labor.reading(x)["labor_context"],"MENGUAT")
        x["initial-jobless-claims"]["strength"]=-1
        self.assertEqual(labor.reading(x)["labor_context"],"CAMPURAN")

    def test_no_advantage(self):
        x={k:dict(strength=1) for k in labor.LEADS}
        rows=[(dict(forecast=100,estimate=200,signals=x),110)]*35
        result=labor.predict(100,x,rows)
        self.assertFalse(result["validation"]["beats_calendar"])
        self.assertIsNone(result["gold_hypothesis"])
