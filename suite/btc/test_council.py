import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from council import ROLES, decide, prepare
from btc import fixture, signal
from market import analyze


class CouncilTests(unittest.TestCase):
    def setUp(self):
        self.packet=dict(snapshot="x",source="HISTORICAL_CSV",signal=dict(side="BUY"),
            facts=dict(technical=dict(quality=dict(grade="ALIGNED_FOR_REVIEW",
            break_direction="BULLISH",reasons=[])),risk=dict(flags=[]),quant=dict(flags=[])))
        self.briefs=dict(execution=dict(flags=[]))
        self.rows=[dict(role=r,snapshot="x",verdict="PASS",evidence="fixture",
                        critique="fixture") for r in ROLES]

    def result(self):
        return decide(self.packet,self.briefs,self.rows)

    def test_both_paper_sides(self):
        for side,direction in (("BUY","BULLISH"),("SELL","BEARISH")):
            self.packet["signal"]["side"]=side
            self.packet["facts"]["technical"]["quality"]["break_direction"]=direction
            r=self.result()
            self.assertEqual(r["paper_side"],side)
            self.assertFalse(r["execution_allowed"])

    def test_incomplete(self):
        self.rows.pop()
        self.assertEqual(self.result()["missing"],["execution"])
        self.assertEqual(self.result()["paper_side"],"WAIT")

    def test_each_veto(self):
        for row in self.rows:
            for verdict in ("VETO","UNCERTAIN"):
                row["verdict"]=verdict
                self.assertEqual(self.result()["paper_side"],"WAIT")
            row["verdict"]="PASS"

    def test_bad_roles_and_snapshot(self):
        for change in (dict(role="bull"),dict(role="risk"),dict(snapshot="old")):
            with self.assertRaises(ValueError):
                decide(self.packet,self.briefs,[dict(self.rows[0],**change)]+self.rows[1:])

    def test_unanimous_cannot_override(self):
        for target in (self.packet["facts"]["risk"],self.packet["facts"]["quant"],
                       self.briefs["execution"]):
            target["flags"]=["block"]
            self.assertEqual(self.result()["paper_side"],"WAIT")
            target["flags"]=[]

    def test_live_recheck(self):
        bars=fixture(1600)
        report=dict(source="MT5_HISTORY_BTCUSD",latest_closed_bar=signal(bars,len(bars)-1),
            market=analyze(bars,bars[-1].time+300),gaps=0,slip_per_fill=1,fee_roundtrip=0)
        broker=dict(demo=True,hedging=True,full_trade_mode=True,spread=1,
                    stop_gap=0,tick_size=.01,requested=len(bars))
        a,_=prepare(report,bars,broker)
        b,_=prepare(report,bars,dict(broker,spread=2))
        c,payload=prepare(report,bars,dict(broker,spread=500))
        self.assertEqual(a["snapshot"],b["snapshot"])
        self.assertNotEqual(a["snapshot"],c["snapshot"])
        self.assertIn("quote_spread_high",payload["briefs"]["execution"]["flags"])

    def test_cli(self):
        cmd=[sys.executable,str(Path(__file__).with_name("btc.py")),"--sample","--council"]
        a=json.loads(subprocess.check_output(cmd))["council"]
        self.assertEqual(set(a["briefs"]),set(ROLES))
        self.assertEqual(a["mode"],"RULES_ONLY")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"reviews.json"
            p.write_text(json.dumps([dict(row,snapshot=a["snapshot"]) for row in self.rows]))
            b=json.loads(subprocess.check_output(cmd+["--reviews",str(p)]))["council"]
            self.assertIn("synthetic_only",b["chief"]["blockers"])
            self.assertEqual(b["chief"]["missing"],[])
            self.assertEqual(b["chief"]["paper_side"],"WAIT")
