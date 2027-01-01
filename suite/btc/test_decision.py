import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from decision import ROLES, arbitrate, load_reviews


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.packet = dict(snapshot="abc",source="HISTORICAL_CSV",signal=dict(side="BUY"),
            facts=dict(technical=dict(quality=dict(grade="ALIGNED_FOR_REVIEW",
            break_direction="BULLISH",reasons=[])),risk=dict(flags=[]),quant=dict(flags=[])))
        self.rows = [dict(snapshot="abc",role=r,verdict="PASS",evidence="test",
                          critique="test") for r in ROLES]

    def test_no_execution(self):
        r=arbitrate(self.packet,self.rows)
        self.assertEqual(r["status"],"PAPER_REVIEW_ONLY")
        self.assertFalse(r["execution_allowed"])

    def test_hard_gates(self):
        self.packet["facts"]["risk"]["flags"]=["stale"]
        self.packet["facts"]["quant"]["flags"]=["stress_unstable"]
        self.packet["signal"]["side"]="SELL"
        self.assertEqual(set(arbitrate(self.packet,self.rows)["blockers"]),
                         {"risk.stale","quant.stress_unstable","conflicting_direction"})

    def test_missing(self):
        r=arbitrate(self.packet,self.rows[:-1])
        self.assertEqual(r["missing"],["risk"])
        self.assertEqual(r["status"],"WAIT")

    def test_veto(self):
        for verdict in ("VETO","UNCERTAIN"):
            self.rows[2]["verdict"]=verdict
            self.assertEqual(arbitrate(self.packet,self.rows)["status"],"WAIT")

    def test_invalid_reviews(self):
        for override in ({"snapshot":"old"},{"role":"risk"},{"verdict":"BUY"},
                         {"evidence":""},{"critique":None},{"extra":1}):
            with self.subTest(override=override), self.assertRaises(ValueError):
                arbitrate(self.packet,[dict(self.rows[0],**override)]+self.rows[1:])

    def test_size(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"r.json"
            p.write_bytes(b" "*32769)
            with self.assertRaises(ValueError):
                load_reviews(p)

    def test_cli_round_trip(self):
        cmd=[sys.executable,str(Path(__file__).with_name("btc.py")),"--sample","--decision"]
        first=json.loads(subprocess.check_output(cmd))["decision"]
        self.assertEqual(first["mode"],"RULES_ONLY")
        for row in self.rows:
            row["snapshot"]=first["packet"]["snapshot"]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"r.json"
            p.write_text(json.dumps(self.rows))
            r=json.loads(subprocess.check_output(cmd+["--reviews",str(p)]))["decision"]
            self.assertIn("synthetic_only",r["chief"]["blockers"])
            self.assertEqual(r["chief"]["missing"],[])
            changed=subprocess.run(cmd+["--fee","1","--reviews",str(p)],capture_output=True)
            self.assertNotEqual(changed.returncode,0)
            self.assertIn(b"Different snapshot",changed.stderr)

    def test_short_data(self):
        r=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name("btc.py")),
                     "--sample","--decision","--bars","300"]))
        self.assertIn("quant.insufficient_history",r["decision"]["chief"]["blockers"])
