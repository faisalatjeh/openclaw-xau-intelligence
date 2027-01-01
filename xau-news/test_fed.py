import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
import fed
from news import scan


class FedTests(unittest.TestCase):
    def setUp(self):
        self.demo=json.loads((fed.HERE/"december2024.example").read_text())
        self.t=self.demo["release_utc"]
        self.p=self.demo["press_utc"]

    def test_archive(self):
        self.assertEqual(len(fed.archive()),12)
        self.assertFalse(fed.projections("20240320")["years"])
        change=fed.projections("20241218")["years"]["2025"]
        self.assertEqual((change["before"],change["after"],change["change_bp"]),(3.375,3.875,50))
        self.assertEqual(fed.projections("20260617")["years"]["2028"]["n_after"],17)

    def test_same_year_only(self):
        r=fed.compare({"2024":[3],"2025":[3,4]},{"2025":[3,4,5],"2026":[5]})
        self.assertEqual(list(r),["2025"])
        self.assertEqual(r["2025"]["change_bp"],50)
        with self.assertRaises(ValueError):
            fed.compare({"2025":[3]},{"2025":[float("nan")]})

    def test_clock(self):
        before=fed.analyze(self.demo,self.t-1)
        self.assertEqual(before["evidence"],{})
        self.assertEqual(before["gold"],"TUNGGU")
        decision=fed.analyze(self.demo,self.t)
        self.assertEqual(decision["evidence"]["decision"],dict(actual_pct=4.5,change_bp=-25))
        self.assertEqual(decision["gold"],"TUNGGU")
        self.assertNotIn("opening",fed.analyze(self.demo,self.p)["evidence"])
        self.assertNotIn("qa",fed.analyze(self.demo,self.t+10800)["evidence"])
        self.assertEqual(fed.analyze(self.demo,self.t+14400)["gold"],"TEKANAN_TURUN")

    def test_late_expectation(self):
        self.demo["expectation"]=dict(known=self.t,upper=4.75)
        self.assertNotIn("surprise_bp",fed.analyze(self.demo,self.t)["evidence"]["decision"])

    def test_disagreement(self):
        self.demo["expectation"]=dict(known=self.t-60,upper=4.75)
        self.assertEqual(fed.analyze(self.demo,self.t)["gold"],"CAMPURAN")

    def test_no_double_chair(self):
        del self.demo["dots"]
        self.assertEqual(fed.analyze(self.demo,self.p+36000)["gold"],"TUNGGU")

    def test_markers(self):
        self.assertEqual(fed.language("If inflation remains elevated, a change might follow."),{})
        self.assertFalse(fed.language("We do not expect a faster pace of cuts."))
        self.assertEqual(fed.changes("inflation remains elevated","inflation remains elevated")["added"],[])
        self.assertEqual(fed.changes("","Downside risks to employment have increased.")["tone"],"DOVISH")

    def test_premature_text(self):
        self.demo["opening"]["known"]=self.p-1
        with self.assertRaises(ValueError):
            fed.analyze(self.demo,self.p+1)

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"ticks.csv"
            rows=[(self.t-1,100),(self.t+60,103),(self.t+300,98),(self.t+900,105),
                  (self.p-1,110),(self.p+60,109),(self.p+300,109)]
            file.write_text("symbol,time_msc,bid,ask\n"+"".join(
                f"XAUUSD,{t*1000},{b},{b+.1}\n" for t,b in rows))
            early=fed.replay(self.demo,self.t+61,file,"XAUUSD")
            self.assertEqual(early["decision"]["path"],"TUNGGU")
            self.assertNotIn("conference",early)
            full=fed.replay(self.demo,self.p+900,file,"XAUUSD")
            self.assertEqual(full["decision"]["path"],"BERBALIK_LALU_KEMBALI")
            self.assertEqual(full["conference"]["path"],"SEARAH")

    def test_news_observer(self):
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        for dt in (-8,5):
            t=self.t+dt
            raw=f"{t};XAUUSD;{t};2600;2601\n{self.t};fed-interest-rate-decision;4.5;4.75;{'4.5' if dt>0 else ''};;1"
            event=scan(db,raw,t,fed_context=self.demo)["events"][0]
        self.assertEqual(event["fed"]["calendar_rate"]["surprise_bp"],0)
        self.assertNotIn("context",event["fed"])
        self.assertFalse(scan(db,raw,t)["execution"])

    def test_phase_binding(self):
        del self.demo["historical_demo"]
        result=fed.observe({"fomc-statement"},self.t,self.t+15000,dict(locked={}),{},self.demo)
        self.assertNotIn("qa",result["context"]["evidence"])
        other=fed.observe({"fomc-statement"},self.t+3600,self.t+15000,dict(locked={}),{},self.demo)
        self.assertNotIn("context",other)
