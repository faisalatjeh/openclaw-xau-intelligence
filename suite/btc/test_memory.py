import sqlite3
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from btc import fixture
from memory import record, recall, diagnose, hypothesis, retest, MODES


def case(fixed, alt):
    return dict(profile="scalp",side="BUY",
                exits={m:dict(net_r=fixed if m=="fixed" else alt,reason="SL") for m in MODES})


class MemoryTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/"research.sqlite"
        self.bars=fixture(1200)

    def run_sim(self,src="SYNTHETIC",fee=0):
        return record(self.bars,src,1,fee,self.path)

    def test_duplicate(self):
        a=self.run_sim()
        b=self.run_sim()
        self.assertFalse(a["cached"])
        self.assertTrue(b["cached"])
        self.assertEqual(len(recall(path=self.path)),1)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM cases").fetchone()[0],
                             a["training_cases"]+a["holdout_cases"])

    def test_keys(self):
        ids={self.run_sim()["id"],self.run_sim(fee=1)["id"],self.run_sim("HISTORICAL_CSV")["id"]}
        self.assertEqual(len(ids),3)

    def test_read(self):
        self.assertEqual(recall(path=self.path),[])
        r=self.run_sim()
        rec=recall(r["id"],self.path)
        self.assertIn("synthetic",rec["report"]["flags"])
        self.assertFalse(rec["report"]["execution_allowed"])
        self.assertEqual(set(rec["latest_cases"][0]["exits"]),set(MODES))
        with self.assertRaises(ValueError):
            recall("invalid",self.path)

    def test_held_out(self):
        self.bars=fixture()
        a=self.run_sim()
        self.assertIsNotNone(a["hypothesis"])
        self.bars=[replace(b,spread=0) if b.time>=a["holdout_from"] else b for b in self.bars]
        b=self.run_sim()
        self.assertIn("history_quality",b["flags"])
        self.assertEqual(a["hypothesis"],b["hypothesis"])
        self.assertEqual(b["retest"]["status"],"INSUFFICIENT")

    def test_drift(self):
        rows=[case(.25,0)]*10+[case(-.25,0)]*10
        self.assertEqual(diagnose(rows)["drift"]["status"],"DECLINE")
        self.assertEqual(diagnose(rows[1:])["drift"]["status"],"INSUFFICIENT")
        self.assertEqual(diagnose(rows)["repeated_loss_groups"][0]["losses"],10)

    def test_thresholds(self):
        rows=[case(-1,1)]*20
        self.assertIsNone(hypothesis(rows[:-1]))
        self.assertIsNone(hypothesis([case(1,2)]*20))
        idea=hypothesis(rows)
        self.assertEqual(retest(rows[:9],idea)["status"],"INSUFFICIENT")
        self.assertEqual(retest(rows[10:],idea)["status"],"REVIEW_ONLY")
        self.assertEqual(retest([case(1,-1)]*10,idea)["status"],"REJECT")

    def test_drawdown(self):
        idea=hypothesis([case(-1,1)]*20)
        result=retest([case(.1,1)]*9+[case(.1,-2)],idea)
        self.assertEqual(result["status"],"REJECT")
