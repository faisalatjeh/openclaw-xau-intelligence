import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from council import review
from intelligence import example
from learning import (connect,diagnostics,evidence,learn,propose,recall,
                      remember,retest,reviewers,save)
from management import MODES,phase
from test_council import packet,rounds
from test_management import idea
from xau import Candle


def trade(net,session="London",signature="abc"):
    return dict(state="MATCHED",session=session,side="BUY",plan=idea(),
                evidence=signature,exits=dict(fixed=dict(reason="SL" if net<0 else "TP",net_r=net)))


def scores(n=30):
    return {m:dict(n=n,net=2 if m=="lock" else 1,closed_dd=1) for m in MODES}


class LearningTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path=Path(d.name)/"journal.sqlite3"
        self.src="HISTORICAL_CSV"

    def test_empty(self):
        self.assertEqual(recall(self.path),[])
        self.assertFalse(self.path.exists())
        with self.assertRaises(ValueError):
            recall(self.path,"unknown")

    def test_dedup_and_revision(self):
        r=packet()
        first=remember(r,self.src,self.path)
        again=remember(r,self.src,self.path)
        self.assertEqual(first["id"],again["id"])
        self.assertTrue(again["cached"])
        r["cost_per_oz"]+=.01
        self.assertNotEqual(remember(r,self.src,self.path)["id"],first["id"])
        self.assertEqual(len(recall(self.path)),2)
        self.assertEqual(recall(self.path,first["id"])["report"]["cost_per_oz"],.1)

    def test_session_and_drift(self):
        rows=[trade(.2)]*10+[trade(-.5,"London+New_York")]*10+[dict(state="WAIT")]
        r=diagnostics(rows)
        self.assertEqual(r["sessions_r"]["London"]["n"],10)
        self.assertEqual(r["sessions_r"]["London+New_York"]["net"],-5)
        self.assertEqual(r["drift"]["status"],"DECLINE")
        self.assertEqual(r["repeated_losses"][0]["count"],10)
        self.assertEqual(diagnostics(rows[1:])["drift"]["status"],"INSUFFICIENT")
        self.assertFalse(diagnostics(rows[-3:])["repeated_losses"])

    def test_exclusions(self):
        rows=[dict(trade(-1),state=s) for s in ("BUSY","WAIT","GAP","UNRESOLVED","EXPIRED")]
        self.assertFalse(diagnostics(rows)["sessions_r"])
        with closing(connect(self.path)) as db:
            self.assertEqual(reviewers(db,rows,self.src)["linked_cases"],0)

    def test_no_promotion(self):
        r=dict(early=dict(exits_r=scores()),later=dict(exits_r=scores(15)),flags=[])
        a=retest(r,self.src)
        self.assertFalse(a["automatic_change"])
        self.assertEqual(a["status"],"REVIEW_ONLY")
        self.assertEqual(retest(r,"SYNTHETIC")["status"],"HOLD")
        r["later"]["exits_r"]["lock"]["net"]=-1
        r["later"]["exits_r"]["combined"]["net"]=100
        b=retest(r,self.src)
        self.assertEqual(a["candidate"],b["candidate"])
        self.assertEqual(b["status"],"REJECT")
        r["flags"]=["later_incomplete_pairs"]
        self.assertEqual(retest(r,self.src)["status"],"HOLD")

    def test_minimum(self):
        self.assertIsNone(propose(scores(29)))
        r=scores()
        r["lock"]["closed_dd"]=2
        self.assertIsNone(propose(r))

    def test_votes_exact_context(self):
        r=packet()
        a,b=rounds(r)
        b[0]["vote"]="VETO"
        b[1]["vote"]="UNCERTAIN"
        r["council"]=review(r,self.src,a,b)
        first=remember(r,self.src,self.path)
        rows=[trade(-1,signature=evidence(r)),trade(1)]
        with closing(connect(self.path)) as db:
            result=reviewers(db,rows,self.src)
            self.assertEqual(result["linked_cases"],1)
            self.assertEqual(result["approved"],0)
            self.assertEqual(rows[0]["council_id"],first["id"])
            self.assertEqual(result["by_role"][b[0]["role"]]["agreement"],1)
            self.assertIsNone(result["by_role"][b[1]["role"]]["agreement"])
            self.assertEqual(result["by_role"][b[2]["role"]]["agreement"],0)
            self.assertEqual(reviewers(db,rows,"SYNTHETIC")["linked_cases"],0)

    def test_first_complete_only(self):
        r=packet()
        a,b=rounds(r)
        remember(dict(r,council=review(r,self.src,a)),self.src,self.path)
        first=remember(dict(r,council=review(r,self.src,a,b)),self.src,self.path)
        b[0]["vote"]="VETO"
        remember(dict(r,council=review(r,self.src,a,b)),self.src,self.path)
        rows=[trade(1,signature=evidence(r))]
        with closing(connect(self.path)) as db:
            result=reviewers(db,rows,self.src)
        self.assertEqual(rows[0]["council_id"],first["id"])
        self.assertEqual(result["approved"],1)

    @patch("management.decide")
    def test_log_and_outcome(self,decision):
        p=idea()
        decision.return_value=dict(side="BUY",plan=p,candidates=[p],blockers=[])
        market=dict(frames={"M1":{},"M5":{}},sessions={"Tokyo":{"active":True}})
        prices=[Candle(240,100,101,99,100,.1),Candle(300,99.9,101,99,100,.1),
                Candle(360,100,105,99,104,.1)]
        h=SimpleNamespace(rows={"M1":prices},at=lambda t:market)
        log=[]
        phase(h,1,3,.1,log=log)
        self.assertEqual(log[0]["state"],"MATCHED")
        self.assertEqual(log[0]["filled"],300)
        self.assertEqual(set(log[0]["exits"]),set(MODES))
        self.assertEqual(log[0]["session"],"Tokyo")
        self.assertEqual(log[0]["evidence"],evidence(dict(market,decision=decision.return_value,cost_per_oz=.1)))
        log=[]
        phase(h,1,2,.1,log=log)
        self.assertEqual(log[0]["state"],"UNRESOLVED")

    def test_matched_filter(self):
        with closing(connect(self.path)) as db, db:
            result=save(db,"study",self.src,{},logs=dict(early=[
                dict(at=300,state="MATCHED"),dict(at=600,state="WAIT")]))
        r=recall(self.path,result["id"],1,True)
        self.assertEqual(r["latest"][0]["at"],300)
        with self.assertRaises(ValueError):
            recall(self.path,matched=True)

    def test_study(self):
        data,cutoff=example(True)
        data["M1"]=data["M1"][-600:]
        result=learn(data,cutoff,.1,None,"SYNTHETIC",self.path)
        self.assertFalse(result["execution"])
        rows=recall(self.path,result["journal"]["id"],4)["latest"]
        self.assertEqual(len(rows),4)
        self.assertGreater(rows[0]["at"],rows[-1]["at"])
        with self.assertRaises(ValueError):
            recall(self.path,limit=999)
