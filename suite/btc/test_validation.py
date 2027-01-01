import unittest
from dataclasses import replace
from btc import fixture
from validation import validate, pick, MODES


class ValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bars = fixture(1840)
        cls.report = validate(cls.bars,1,2)
        cls.windows = cls.report["windows"]

    def test_contiguous_tests(self):
        for a,b in zip(self.windows,self.windows[1:]):
            self.assertEqual(a["test_until_exclusive"],b["test_from"])
        self.assertEqual(self.windows[-1]["test_until_exclusive"],self.bars[-1].time+300)

    def test_future_cannot_change_selection(self):
        cut = self.windows[0]["test_from"]
        changed = [replace(b,spread=500) if b.time>=cut else b for b in self.bars]
        w = validate(changed,1,2)["windows"][0]
        self.assertEqual(w["training"],self.windows[0]["training"])
        self.assertEqual(w["selected"],self.windows[0]["selected"])
        self.assertNotEqual(w["test"],self.windows[0]["test"])

    def test_no_candidate(self):
        self.assertEqual(pick({m:dict(trades=19,net_r=100) for m in MODES}),"WAIT")

    def test_costs_and_rollup(self):
        self.assertTrue(any(w["test"]!=w["stress"] for w in self.windows))
        for case in ("test","stress"):
            expected = sum(w[case][w["selected"]]["net_r"] for w in self.windows
                           if w["selected"]!="WAIT")
            self.assertAlmostEqual(self.report["summary"]["rolling"][case]["net_r"],expected)

    def test_zero_spread(self):
        r = validate([replace(b,spread=0) for b in self.bars],0,0)
        self.assertIn("missing_spread",r["flags"])
        self.assertEqual(r["summary"]["rolling"]["test"]["trades"],0)

    def test_invalid_windows(self):
        for f in (0,1,10,11):
            with self.assertRaises(ValueError):
                validate(self.bars,1,2,f)
