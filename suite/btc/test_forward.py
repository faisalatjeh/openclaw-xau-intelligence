import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
from btc import Bar, STEP
from council import ROLES
from deploy import plan
from entry import plans
from forward import update


class ForwardTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"paper.sqlite"
        self.bars=[Bar(1740787200,100,101,99,100,1)]
        self.signal=dict(side="BUY",profile="scalp",distance=10,reward_r=2,
                         max_spread=2,max_drift=3,hold_bars=6)
        self.chief=dict(paper_side="BUY",status="PAPER_REVIEW_ONLY",blockers=[],
                         verdicts=dict.fromkeys(ROLES,"PASS"))
        self.res=dict(source="MT5_HISTORY_BTCUSD",audit=dict(status="DEMO_REVIEW_ONLY",flags=[]),
            council=dict(snapshot="sample",chief=self.chief,mode="SUPPLIED_REVIEWS"),
            entry=dict(review="MARKET"),latest_closed_bar=self.signal)

    def cycle(self,delay=1):
        b=self.bars[-1]
        self.signal["bar"]=b.time
        self.res["entry"]["alternatives"]=plans(self.signal,b,0,0)
        return update(self.res,self.bars,self.path,lambda:b.time+STEP+delay)

    def add(self,high=102,low=99):
        self.bars.append(Bar(self.bars[-1].time+STEP,100,high,low,100,1))

    def test_delay_and_reopen_database(self):
        self.assertEqual(self.cycle()["action"],"QUEUED")
        self.assertEqual(self.cycle()["action"],"POSITION_OR_PENDING")
        self.add(150,50)
        self.assertEqual(self.cycle()["active"]["status"],"PENDING")
        self.add()
        self.assertEqual(self.cycle()["active"]["fill"],101)
        self.assertEqual(self.cycle()["active"]["status"],"OPEN")
        self.chief["paper_side"]="WAIT"
        self.add(125)
        r=self.cycle()
        self.assertEqual(r["last"]["status"],"TP")
        self.assertEqual(r["net_r"],2)
        self.assertEqual(self.cycle()["closed"],1)

    def test_ambiguous_daily_stop(self):
        self.cycle()
        for expected in ("QUEUED","DAILY_STOP"):
            self.add()
            self.add(125,80)
            r=self.cycle()
            self.assertEqual(r["last"]["status"],"SL")
            self.assertEqual(r["action"],expected)
        self.assertEqual(r["net_r"],-2)

    def test_short(self):
        self.signal["side"]=self.chief["paper_side"]="SELL"
        self.cycle()
        self.add()
        self.add(101,77)
        self.assertEqual(self.cycle()["last"]["status"],"TP")

    def test_missing_or_changed(self):
        self.cycle()
        self.add()
        self.add()
        self.cycle()
        good=self.bars.copy()
        self.bars[-1]=replace(self.bars[-1],high=120)
        with self.assertRaises(ValueError):
            self.cycle()
        self.bars=good
        self.assertEqual(self.cycle()["active"]["status"],"OPEN")
        self.add()
        self.bars[-1]=replace(self.bars[-1],time=self.bars[-1].time+STEP)
        with self.assertRaises(ValueError):
            self.cycle()

    def test_limit_expiry(self):
        self.res["entry"]["review"]="LIMIT"
        self.cycle()
        for _ in range(3):
            self.add()
        self.assertEqual(self.cycle()["last"]["status"],"EXPIRED")

    def test_stop(self):
        self.res["entry"]["review"]="STOP"
        self.cycle()
        self.add()
        self.add(105)
        self.assertEqual(self.cycle()["active"]["fill"],103.5)

    def test_blocked(self):
        self.assertEqual(self.cycle(STEP)["action"],"EXPIRED")
        self.res["audit"]["flags"]=["bad"]
        self.assertEqual(self.cycle()["action"],"WAIT")
        self.res["audit"]["flags"]=[]
        self.chief["verdicts"]["risk"]="VETO"
        self.assertEqual(self.cycle()["action"],"WAIT")
        self.res["source"]="SYNTHETIC"
        with self.assertRaises(ValueError):
            self.cycle()

    def test_timeout(self):
        self.cycle()
        for _ in range(7):
            self.add()
        self.assertEqual(self.cycle()["last"]["status"],"TIME")

    def test_dashboard(self):
        from dashboard import publish
        r=self.cycle()
        self.res.update(forward=r,slip_per_fill=0,fee_roundtrip=0,count=2000,
                        memory=dict(id="test",retest=dict(status="INSUFFICIENT")))
        self.res["audit"].update(adaptive_windows_summary=None,median_spread=1,p95_spread=1)
        self.res["council"]["briefs"]=dict.fromkeys(ROLES)
        self.res["entry"]["reason"]="historical_research_only"
        out=publish(self.res,self.path.with_name("empty.sqlite"))
        doc=Path(out["dashboard"]).read_text(encoding="utf-8")
        self.assertIn("PENDING",doc)
        self.assertIn("MARKET",doc)

    def test_schedule(self):
        with self.assertRaises(ValueError):
            plan("BTCUSD","main",2400,0,0,False,True)
        self.assertIn("--forward",plan("BTCUSD","main",2400,0,0,True,True)[-1])
