import sqlite3
import unittest
from unittest.mock import patch
import inflation as cpi
from news import scan


class InflationTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.at=1800000000

    def run_wire(self,lead=315,actual="",count=3,context=None,forecast=.2):
        at=self.at
        t=at-lead
        core="consumer-price-index-ex-food-energy-mm"
        raw=(f"{t};XAUUSD;{t};2100;2101\n"
             f"{at};consumer-price-index-mm;{forecast};0.1;{actual};;1\n"
             f"{at};{core};{forecast};0.1;{actual};;1\n"
             f"{at-86400};producer-price-index-mm;;0.1;0.3;;H\n"
             f"{at-172800};average-hourly-earnings-mm;;0.3;0.2;;H\n")
        for i in range(1,count+1):
            raw+=f"{at-30*86400*i};{core};;0.2;0.4;;H\n"
        return scan(self.db,raw,t,context)["events"][0]

    def test_public_data(self):
        rows=cpi.archive()
        self.assertEqual(len(rows),43)
        self.assertEqual(rows[-1]["core"],.3)
        for r in rows:
            for source in r["sources"].values():
                self.assertLess(cpi.unix(source),r["at"]-300)
        self.assertEqual(rows[0]["x"]["ppi"],1)
        audit=cpi.evaluate()
        self.assertEqual(audit["scores"]["core"]["n"],24)
        self.assertEqual(audit["holdout_2025_jan_aug"]["headline"]["n"],8)

    def test_future_outcome(self):
        rows=cpi.archive()
        future=rows[14]
        before=cpi.predict(rows[:14],future["x"],"headline",cpi.BASIC)
        future["headline"]=99
        self.assertEqual(before,cpi.predict(rows[:14],future["x"],"headline",cpi.BASIC))

    def test_live_lock(self):
        snapshot=self.run_wire()["cpi"]
        self.assertEqual(snapshot["status"],"EKSPERIMENTAL")
        self.assertEqual(snapshot["targets"]["core"]["estimate"],.4)
        self.assertIsNone(snapshot["targets"]["headline"]["expanded"])
        self.assertEqual(snapshot,self.run_wire(60,forecast=.6)["cpi"])
        post=self.run_wire(-5,actual=".7")
        self.assertEqual(snapshot["targets"],post["cpi"]["targets"])
        self.assertEqual(post["cpi"]["first_seen"]["core"]["error_pp"],.3)
        self.assertEqual(post["cpi"]["first_seen"]["core"]["calendar_error_pp"],.5)
        self.assertEqual(post["bias"],"TURUN")

    def test_missing_core(self):
        result=self.run_wire(count=2)["cpi"]
        self.assertEqual(result["status"],"DATA_KURANG")
        self.assertEqual(result["gold"],"TUNGGU")

    def test_no_early_or_late_prediction(self):
        self.assertEqual(self.run_wire(120)["cpi"]["status"],"NO_PRE_RELEASE_SNAPSHOT")
        self.assertEqual(self.run_wire(110,actual=".4")["cpi"]["status"],"INVALID_EARLY")

    def test_context(self):
        t=self.at
        ctx=dict(release_utc=t,gas=dict(known=t-900,value=2),wti=dict(known=t-900,value=-1),
                 shelter=dict(known=t-900,value=.3),
                 fed=[dict(meeting=t+86400,known=t-3600,cut_pct=30),
                      dict(meeting=t+86400,known=t-900,cut_pct=45)])
        r=self.run_wire(context=ctx)["cpi"]
        self.assertEqual(r["fed_context"]["change_pp"],15)
        self.assertIsNotNone(r["targets"]["headline"]["expanded"])
        self.assertEqual(cpi.supplementary(ctx,t+1,t-315),({},None))
        ctx["fed"][1]["known"]=t
        ctx["gas"]["known"]=t
        x,fed=cpi.supplementary(ctx,t,t-315)
        self.assertIsNone(fed)
        self.assertNotIn("gas",x)

    def test_conflict(self):
        with patch("inflation.predict",return_value=.1):
            self.assertEqual(self.run_wire(forecast=.3)["cpi"]["gold"],"CAMPURAN")

    def test_threshold(self):
        with patch("inflation.predict",return_value=.5):
            self.assertEqual(self.run_wire(forecast=.3)["cpi"]["gold"],"TEKANAN_TURUN")
