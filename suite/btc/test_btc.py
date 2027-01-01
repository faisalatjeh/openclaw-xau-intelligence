import ast
import math
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import btc
import feed


class Tests(unittest.TestCase):
    def setUp(self):
        self.bars=btc.fixture(600)
        self.b=self.bars[-1]
        self.s=dict(side="BUY",profile="scalp",bar=self.b.time,reference_bid=1000,
                    distance=30.0,reward_r=2,max_spread=8,max_drift=15,hold_bars=6)
        self.t=NS(time=self.b.time+300,bid=1000.,ask=1005.)

    def test_no_order_api(self):
        for name in ("btc.py","feed.py"):
            tree=ast.parse(Path(__file__).with_name(name).read_text(encoding="utf-8"))
            self.assertFalse(any(isinstance(n,ast.Attribute) and n.attr in
                                ("order_send","login","symbol_select") for n in ast.walk(tree)))

    def test_nan(self):
        for k in ["high","low","open","close","spread"]:
            with self.subTest(k=k), self.assertRaises(ValueError):
                btc.check(self.bars[:-1]+[replace(self.b,**{k:math.nan})])

    def test_duplicates(self):
        with self.assertRaises(ValueError):
            btc.check(self.bars+[self.b])

    def test_gap(self):
        b=self.bars[:-2]+[self.b]
        self.assertEqual(btc.signal(b,len(b)-1)["reason"],"warmup_or_gap")

    def test_wide(self):
        self.bars[-1]=replace(self.b,spread=1000)
        self.assertEqual(btc.signal(self.bars,599)["reason"],"spread")

    def test_no_future(self):
        for i in range(288,599,9):
            self.assertEqual(btc.signal(self.bars,i),btc.signal(self.bars[:i+1],i))

    def test_holdout(self):
        a=btc.research(self.bars,1,2)
        b=btc.research(self.bars[:-30]+[replace(x,spread=500) for x in self.bars[-30:]],1,2)
        self.assertEqual(a["training"],b["training"])
        self.assertEqual(a["candidate_from_train"],b["candidate_from_train"])

    def test_delay_drift_and_cost(self):
        for bid,spread,age in [(1000,9,1),(1000,5,60),(1000,5,-1),(1020,5,0)]:
            self.assertIsNone(btc.enter(self.s,bid,spread,1,self.t.time+age))

    def test_sl_first_gap(self):
        p=btc.enter(self.s,1000,5,1,self.t.time)
        self.assertEqual(p["price"],1006)
        self.assertEqual(btc.exit_at(p,950,1100,1000,1020,self.t.time),("SL",976))
        self.assertEqual(btc.exit_at(p,950,980,955,955,self.t.time),("SL",955))
        self.assertAlmostEqual(btc.outcome(p,976,1,2),-1.1)

    def test_short(self):
        p=btc.enter(dict(self.s,side="SELL"),1000,5,1,self.t.time)
        self.assertEqual((p["price"],p["sl"],p["tp"]),(999,1029,939))
        self.assertEqual(btc.exit_at(p,1000,1020,1000,1010,p["expires"]),("TIME",1010))

    def test_tick_duplicate_restart_daily_guard(self):
        db=feed.database(":memory:")
        run=lambda s:feed.tick(db,"Exness/BTCUSD",self.t,s,1,0)
        self.assertEqual(run(self.s)[0]["event"],"OPEN")
        self.assertFalse(run(self.s))
        self.t.bid=930.
        self.t.ask=935.
        self.assertEqual(run(self.s)[0]["event"],"SL")
        self.t.time+=300
        self.t.bid=1000.
        self.t.ask=1005.
        self.assertEqual(run(dict(self.s,bar=self.b.time+300))[0]["reason"],"daily_stop")
        db.close()

    def test_stale(self):
        api=NS(account_info=lambda:NS(server="Exness"), terminal_info=lambda:NS(connected=True),
               symbol_info_tick=lambda s:self.t)
        with patch("feed.time.time",return_value=self.t.time+31),self.assertRaises(RuntimeError):
            feed.quotes(api,"BTCUSD","Exness")

    def test_mt5_closed_only(self):
        def copy(sym,tf,pos,n):
            self.assertEqual((sym,tf,pos,n),("BTCUSD",5,1,600))
            return [vars(b) for b in self.bars]
        api=NS(copy_rates_from_pos=copy,TIMEFRAME_M5=5)
        self.assertEqual(feed.history(api,"BTCUSD",.01,600,self.t)[0].spread,.05)

    def test_other_symbols(self):
        for sym in ["BTCUSDT","XAUUSD","BTCUSD;exit"]:
            with self.assertRaises(ValueError):
                feed.connect(sym)


if __name__=="__main__":
    unittest.main()
