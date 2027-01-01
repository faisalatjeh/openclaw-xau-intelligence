import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from council import review, read_rows, ROLES, PEER
from decision import decide
from test_decision import frame
from xau import Candle


def packet(side="BUY"):
    frames={k:frame() for k in ("M1","M5","M15","H1","H4","D1")}
    if side=="SELL":
        for f in frames.values():
            f.update(bias="DOWN",event="BOS_DOWN",regime="TREND_DOWN",efficiency=-.6,pivot_high=102)
    r=dict(frames=frames,flags=[],warnings=[],sessions={},status="RESEARCH_ONLY",
           asof_utc=600,macro_source="USER_FILE",macro=dict(asof=600,bias="NEUTRAL",flags=[]),
           cost_per_oz=.1,execution=False)
    r["decision"]=decide(r,Candle(540,99,101,98,99.9,.1))
    return r


def responses(key,second=False):
    return [dict(round_id=key,role=r,vote="PASS",evidence="Test fixture only",
                 **({"peer":PEER[r]} if second else {})) for r in ROLES]


def rounds(r,source="HISTORICAL_CSV"):
    first=responses(review(r,source)["snapshot"])
    second=responses(review(r,source,first)["challenge_id"],True)
    return first,second


class CouncilTests(unittest.TestCase):
    def setUp(self):
        self.data=packet()
        self.src="HISTORICAL_CSV"
        self.a,self.b=rounds(self.data)

    def result(self):
        return review(self.data,self.src,self.a,self.b)["chief"]

    def test_all_pass_paper_only(self):
        for side in ("BUY","SELL"):
            r=packet(side)
            chief=review(r,self.src,*rounds(r))["chief"]
            self.assertEqual(chief["side"],side)
            self.assertEqual(chief["plan"],r["decision"]["plan"])
            self.assertFalse(chief["execution"])

    def test_briefs(self):
        r=review(self.data,self.src)
        self.assertEqual(set(r["briefs"]),set(ROLES))
        self.assertEqual(len(ROLES),8)
        self.assertEqual(r["mode"],"RULES_ONLY")
        self.assertEqual(r["chief"]["side"],"WAIT")
        self.assertIsNone(r["chief"]["plan"])
        for k in ROLES:
            self.assertNotEqual(PEER[k],k)
            self.assertEqual(PEER[PEER[k]],k)

    def test_order_independent(self):
        self.a.reverse()
        self.assertEqual(self.result()["side"],"BUY")

    def test_all_initial_vetoes_persist(self):
        for row in self.a:
            row["vote"]="VETO"
            self.b=responses(review(self.data,self.src,self.a)["challenge_id"],True)
            self.assertEqual(self.result()["side"],"WAIT")
            row["vote"]="PASS"

    def test_all_second_uncertain(self):
        for row in self.b:
            row["vote"]="UNCERTAIN"
            self.assertIn("challenge."+row["role"]+".UNCERTAIN",self.result()["blockers"])
            row["vote"]="PASS"

    def test_incomplete(self):
        self.b.pop()
        self.assertIsNone(self.result()["plan"])
        self.a.pop()
        with self.assertRaises(ValueError):
            self.result()

    def test_stale_snapshot(self):
        self.data["cost_per_oz"]=.11
        with self.assertRaises(ValueError):
            self.result()

    def test_changed_evidence(self):
        self.a[1]["evidence"]="Different assessment"
        with self.assertRaises(ValueError):
            self.result()

    def test_wrong_peer(self):
        self.b[0]["peer"]="bull"
        with self.assertRaises(ValueError):
            self.result()

    def test_bad_rows(self):
        for change in (dict(role="chief"),dict(role=self.a[1]["role"]),dict(vote="BUY"),
                       dict(evidence=" "),dict(evidence="A"*601),dict(price=999)):
            with self.assertRaises(ValueError):
                review(self.data,self.src,[dict(self.a[0],**change)]+self.a[1:])

    def test_file_checks(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.json"
            for contents in ('[{"vote":"PASS","vote":"VETO"}]'," "*32769):
                p.write_text(contents)
                with self.assertRaises(ValueError):
                    read_rows(p)

    def test_hard_gates(self):
        for issue in ("flags","macro","sl","macro_source","side","status"):
            r=packet()
            if issue=="flags":
                r["flags"].append("SHOCK")
            elif issue=="macro":
                r["macro"]["bias"]="SELL"
            elif issue=="sl":
                r["decision"]["plan"]["sl"]=110
            elif issue=="macro_source":
                r["macro_source"]="OFF"
            elif issue=="side":
                r["decision"]["side"]="SELL"
            else:
                r["status"]="WAIT"
            self.assertEqual(review(r,self.src,*rounds(r))["chief"]["side"],"WAIT")

    def test_live_expiry(self):
        src="MT5_XAUUSD"
        rows=rounds(self.data,src)
        for now,side in ((599,"WAIT"),(600,"BUY"),(659,"BUY"),(660,"WAIT")):
            self.assertEqual(review(self.data,src,*rows,now=now)["chief"]["side"],side)

    def test_cli_rounds(self):
        cmd=[sys.executable,str(Path(__file__).with_name("intelligence.py")),"--example","--council","--example-macro"]
        def run():
            return json.loads(subprocess.check_output(cmd))["council"]
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"a.json",Path(d)/"b.json"
            a.write_text(json.dumps(responses(run()["snapshot"])))
            cmd.extend(["--reviews",str(a)])
            b.write_text(json.dumps(responses(run()["challenge_id"],True)))
            cmd.extend(["--challenges",str(b)])
            r=run()
            self.assertEqual(r["chief"]["missing"],dict(initial=[],challenge=[]))
            self.assertIn("synthetic_only",r["chief"]["blockers"])
            self.assertEqual(r["chief"]["side"],"WAIT")
