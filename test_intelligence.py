import unittest
from datetime import datetime, timezone
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch
from xau import Candle
from intelligence import PERIODS, analyze, describe, structure, zones, sessions, example, terminal


def flat(n):
    return [Candle(1736121600+i*60,10,11,9,10,.1) for i in range(n)]


class IntelligenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data,cls.end=example()

    def test_example(self):
        r=analyze(self.data,self.end)
        self.assertEqual(len(r["frames"]),6)
        self.assertFalse(r["execution"])
        for f in r["frames"].values():
            self.assertEqual(f["status"],"OK")
            self.assertEqual(f["end"],self.end)

    def test_open_bar_ignored(self):
        for name,step in PERIODS.items():
            bars=self.data[name]
            later=bars+[replace(bars[-1],ts=self.end,h=1e6)]
            self.assertEqual(describe(bars,step,self.end),describe(later,step,self.end+step-1))

    def test_missing(self):
        r=analyze({"M5":self.data["M5"]},self.end)
        self.assertIn("M1_MISSING",r["flags"])
        self.assertEqual(r["status"],"WAIT")

    def test_stale(self):
        r=analyze(self.data,self.end+60)
        self.assertIn("M1_STALE",r["flags"])

    def test_gap(self):
        bars=flat(50)
        del bars[-3]
        self.assertEqual(describe(bars,60,bars[-1].ts+60)["status"],"WARMUP")
        bars=self.data["H4"].copy()
        del bars[20]
        r=analyze(dict(self.data,H4=bars),self.end)
        self.assertIn("H4_CHECK_GAPS",r["warnings"])

    def test_no_substitution(self):
        r=analyze({"M1":self.data["M5"]},self.end)
        self.assertIn("M1_CHECK_INTERVAL",r["flags"])

    def test_invalid(self):
        bars=flat(40)
        with self.assertRaises(ValueError):
            describe(bars+bars[-1:],60,bars[-1].ts+60)

    def test_breaks(self):
        bars=flat(42)
        for i,h in [(10,12),(25,13)]:
            bars[i]=replace(bars[i],h=h)
        for i,l in [(16,6),(31,7)]:
            bars[i]=replace(bars[i],l=l)
        bars[-1]=replace(bars[-1],h=15,c=14)
        self.assertEqual(structure(bars)["event"],"BOS_UP")
        bars[-1]=replace(bars[-1],h=11,c=6,l=5)
        self.assertEqual(structure(bars)["event"],"CHOCH_DOWN")

    def test_sweep(self):
        bars=flat(40)
        bars[-1]=replace(bars[-1],h=14,l=8)
        self.assertEqual(structure(bars)["sweep"],["HIGH","LOW"])
        self.assertIn("M1_AMBIGUOUS",analyze({"M1":bars},bars[-1].ts+60)["flags"])

    def test_zone_lifecycle(self):
        bars=flat(40)
        bars[-3]=replace(bars[-3],o=11,c=9)
        bars[-2]=replace(bars[-2],o=9,c=15,h=16)
        bars[-1]=replace(bars[-1],o=15,c=15,l=14,h=16)
        self.assertEqual(set(zones(bars,60)),{"bull_fvg","demand"})
        bars.append(replace(bars[-1],ts=bars[-1].ts+60,l=12))
        self.assertEqual(zones(bars,60)["bull_fvg"]["high"],12)
        bars.append(replace(bars[-1],ts=bars[-1].ts+60,l=9))
        self.assertFalse(zones(bars,60))

    def test_supply(self):
        bars=flat(40)
        bars[-3]=replace(bars[-3],o=9,c=11)
        bars[-2]=replace(bars[-2],o=11,c=5,l=4)
        bars[-1]=replace(bars[-1],o=5,c=5,h=6,l=4)
        self.assertEqual(set(zones(bars,60)),{"bear_fvg","supply"})
        bars[-1]=replace(bars[-1],ts=bars[-1].ts+60)
        self.assertFalse(zones(bars,60))

    def test_dst(self):
        def hours(month,day,h):
            return sessions(datetime(2025,month,day,h,tzinfo=timezone.utc).timestamp())
        self.assertFalse(hours(1,6,12)["New_York"]["active"])
        self.assertTrue(hours(7,7,12)["New_York"]["active"])
        self.assertFalse(hours(1,6,7)["London"]["active"])
        self.assertTrue(hours(7,7,7)["London"]["active"])
        self.assertFalse(any(x["active"] for x in hours(7,6,12).values()))

    def test_shock(self):
        bars=flat(40)
        bars[-1]=replace(bars[-1],h=21)
        self.assertEqual(describe(bars,60,bars[-1].ts+60)["regime"],"SHOCK")

    def test_mt5_native(self):
        api=Mock()
        api.account_info.return_value=SimpleNamespace(server="Exness",login=1)
        api.symbol_info.return_value=SimpleNamespace(currency_base="XAU",currency_profit="USD",
                                                   point=.01,trade_contract_size=100)
        api.copy_rates_from_pos.return_value=[dict(time=b.ts,open=b.o,high=b.h,low=b.l,
                                                 close=b.c,spread=10) for b in flat(100)]
        terminal(api,"XAUUSD")
        for k in PERIODS:
            api.copy_rates_from_pos.assert_any_call("XAUUSD",getattr(api,"TIMEFRAME_"+k),1,100)
        api.order_send.assert_not_called()

    @patch("intelligence.time.time",side_effect=[120,180])
    @patch("export_mt5.collect",return_value=[])
    def test_rollover(self,*args):
        with self.assertRaisesRegex(ValueError,"Minute changed"):
            terminal(Mock(),"XAUUSD")
