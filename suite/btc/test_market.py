import json
import subprocess
import sys
import unittest
from dataclasses import replace
from pathlib import Path

from btc import Bar, STEP
from market import analyze, completed, describe, event


def series(direction=1, length=1440):
    result = []
    for i in range(length):
        x = 60000+10*i*direction
        y = x+10*direction
        result.append(Bar(1740787200+i*STEP,x,max(x,y)+2,min(x,y)-2,y,1))
    return result


class MarketTests(unittest.TestCase):
    def setUp(self):
        self.b = series()
        self.end = self.b[-1].time+STEP

    def test_up_down(self):
        for sign,trend,structure in [(1,"BULLISH","HH_HL"),(-1,"BEARISH","LH_LL")]:
            report = analyze(series(sign),self.end)
            self.assertEqual(report["quality"]["grade"],"ALIGNED_FOR_REVIEW")
            for f in report["frames"].values():
                self.assertEqual((f["trend"],f["structure"]),(trend,structure))

    def test_sideways(self):
        self.assertEqual(describe(series(0,29),1)["trend"],"SIDEWAYS")

    def test_rejections(self):
        b = series(0,29)
        for high,low,expected in [(60010,59998,"FALSE_UP"),(60002,59990,"FALSE_DOWN"),
                                  (60010,59990,"BOTH_REJECTED"),(60002,59998,"INSIDE")]:
            b[-1] = replace(b[-1],high=high,low=low)
            self.assertEqual(event(b)["event"],expected)

    def test_future_invariant(self):
        future = series(length=1450)
        future[1440] = replace(future[1440],high=999999)
        self.assertEqual(analyze(future,self.end+299),analyze(self.b,self.end+299))

    def test_partial_higher_frames(self):
        b = series(length=1441)
        b[-1] = replace(b[-1],high=999999)
        a,c = analyze(self.b,self.end),analyze(b,self.end+300)
        for k in ("M15","H1","H4"):
            self.assertEqual(a["frames"][k],c["frames"][k])
        self.assertEqual(c["frames"]["M5"]["volatility"],"SHOCK")
        self.assertEqual(c["quality"]["grade"],"WAIT")

    def test_resampling(self):
        bar = completed(self.b,48,self.end)[-1]
        self.assertEqual(bar.open,self.b[-48].open)
        self.assertEqual(bar.high,self.b[-1].high)
        self.assertEqual(bar.close,self.b[-1].close)

    def test_gap(self):
        del self.b[-100]
        r = analyze(self.b,self.end)
        self.assertIn("missing_H4",r["quality"]["reasons"])

    def test_stale(self):
        self.assertIn("missing_M5",analyze(self.b,self.end+300)["quality"]["reasons"])

    def test_spread(self):
        self.b[-1] = replace(self.b[-1],spread=50)
        self.assertIn("spread",analyze(self.b,self.end)["quality"]["reasons"])

    def test_cli(self):
        out = subprocess.check_output([sys.executable,str(Path(__file__).with_name("btc.py")),
                                       "--sample","--market"])
        data = json.loads(out)
        self.assertEqual(data["execution"],"LOCAL_SIMULATION_ONLY")
        self.assertEqual(set(data["market"]["frames"]),{"M5","M15","H1","H4"})
