import unittest
from dataclasses import replace
from decision import decide, process, History, compare
from intelligence import example, analyze, PERIODS
from xau import Candle


def frame():
    return dict(status="OK",bias="UP",efficiency=.5,regime="TREND_UP",
                event="BOS_UP",pivot_high=105,pivot_low=98,range_high=110,
                range_low=90,zones={},sweep=[])


def plan(kind="MARKET"):
    return dict(kind=kind,side="BUY",price=100,sl=98,tp=104,expires=600,
                hold_seconds=1800,spread=.1)


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.bar=Candle(0,99,101,98,99.9,.1)
        self.frames={k:frame() for k in PERIODS}
        self.r=dict(frames=self.frames,flags=[],asof_utc=60)

    def test_two_sides(self):
        r=decide(self.r,self.bar)
        self.assertEqual(len(r["candidates"]),6)
        self.assertEqual(r["side"],"BUY")
        self.assertEqual(r["plan"]["kind"],"MARKET")
        self.assertFalse(r["execution"])
        for f in self.frames.values():
            f.update(bias="DOWN",event="BOS_DOWN",regime="TREND_DOWN",efficiency=-.6,pivot_high=102)
        self.assertEqual(decide(self.r,self.bar)["side"],"SELL")

    def test_flags(self):
        self.r["flags"]=["M5_SHOCK"]
        self.assertEqual(decide(self.r,self.bar)["side"],"WAIT")
        self.assertEqual(decide(self.r,None)["candidates"],[])

    def test_cost(self):
        self.assertIsNone(decide(self.r,self.bar,5)["plan"])

    def test_structural_ceiling(self):
        for f in self.frames.values():
            f["range_high"]=100.5
        self.assertEqual(decide(self.r,self.bar)["side"],"WAIT")

    def test_limit_stop(self):
        for f in self.frames.values():
            f.update(event="NONE",range_high=100.5)
            f["zones"]["demand"]=dict(low=99,high=99.5)
        self.assertEqual(decide(self.r,self.bar)["candidates"][0]["kind"],"LIMIT")
        self.frames["M1"]["zones"].clear()
        self.assertEqual(decide(self.r,self.bar)["candidates"][0]["kind"],"STOP")

    def test_both_hit(self):
        bar=replace(self.bar,o=99.9,l=97,h=105)
        reason,r=process(plan(),bar,.1,.1)
        self.assertEqual(reason,"SL")
        self.assertLess(r,-1)

    def test_cancel(self):
        self.assertEqual(process(plan("STOP"),replace(self.bar,h=99.5,l=97,c=99),.1,.1)[0],"INVALID")
        self.assertEqual(process(plan(),replace(self.bar,ts=600),.1,.1)[0],"EXPIRED")
        self.assertEqual(process(plan(),self.bar,.5,.1)[0],"INVALID")
        self.assertEqual(process(plan(),self.bar,.1,.1)[0],"PRICE_REJECT")

    def test_no_early_profit(self):
        p=plan("LIMIT")
        self.assertIsNone(process(p,replace(self.bar,o=102,h=110,l=99),.1,.1))
        self.assertIn("fill",p)
        self.assertEqual(process(p,replace(self.bar,o=95,l=94),.1,.1)[0],"GAP_SL")

    def test_timeout(self):
        p=plan()
        p["hold_seconds"]=60
        self.assertEqual(process(p,replace(self.bar,o=99.9,l=99),.1,.1)[0],"TIME")

    def test_history(self):
        data,end=example(True)
        t=end-600
        h=History(data,end)
        self.assertEqual(h.at(t),analyze(data,t))
        newer=h.at(end)
        self.assertEqual(newer,analyze(data,end))
        self.assertEqual(h.at(t),analyze(data,t))
        self.assertEqual(h.at(end+60),analyze(data,end+60))

    def test_split(self):
        data,end=example(True)
        data["M1"]=data["M1"][-600:]
        result=compare(data,end,.1)
        self.assertGreater(result["later"]["checks"],0)
        self.assertGreaterEqual(result["start_utc"],data["M1"][31].ts+60)
        data["M1"]=[replace(b,spread=50) if b.ts>=result["split_utc"] else b for b in data["M1"]]
        self.assertEqual(result["early"],compare(data,end,.1)["early"])

    def test_missing_history(self):
        data,end=example()
        with self.assertRaises(ValueError):
            compare(data,end,.1)


class BundleTests(unittest.TestCase):
    def test_six_exports(self):
        from unittest.mock import Mock, patch
        from export_mt5 import bundle
        api=Mock()
        def sample(api,symbol,n,key):
            return [Candle(1609459200+j*PERIODS[key],10,11,9,10,.1) for j in range(n)]
        with patch("export_mt5.collect",side_effect=sample):
            data,stamp=bundle(api,"XAUUSD",1000)
            self.assertEqual(set(data),set(PERIODS))
            self.assertEqual(len(data["M1"]),1000)
            self.assertGreater(len(data["D1"]),100)
            api.order_send.assert_not_called()
