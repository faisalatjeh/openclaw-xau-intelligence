import unittest
from dataclasses import replace
from unittest.mock import Mock
from types import SimpleNamespace
from export_mt5 import collect
from xau import assess, compare, replay, size, synthetic, verify


class Research(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bars=synthetic()

    def test_session(self):
        result=replay(self.bars[:540])
        self.assertEqual(result["breaks"],1)
        self.assertEqual(result["states"]["WARMUP"],66)

    def test_caps(self):
        for used in range(0,90):
            for cost in (50,150,250,9000):
                volume=size(10000,used,cost,.0025,.0075)
                self.assertLessEqual(volume*cost,min(25,max(0,75-used))+1e-9)
                self.assertEqual(volume,round(volume,2))

    def test_no_minimum_override(self):
        self.assertEqual(size(100,0,100,.0025,.0075),0)

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            size(100,0,100,.02,.01)

    def test_bad_bar(self):
        for changes in [dict(spread=0),dict(h=float("nan")),dict(ts=self.bars[1].ts),dict(l=-3)]:
            with self.assertRaises(ValueError):
                verify([replace(self.bars[0],**changes)]+self.bars[1:])

    def test_spread(self):
        self.assertEqual(assess(self.bars[:75],10)[1],0)

    def test_book(self):
        ledger=replay(self.bars)["ledger"]
        self.assertTrue(ledger)
        for stamp in set(p["opened"] for p in ledger):
            active=[p for p in ledger if p["opened"]<=stamp<=p["exit_bar"]]
            self.assertEqual(len(active),len(set(p["name"] for p in active)))
            self.assertEqual(len(set(p["d"] for p in active)),1)
            balance=10000+sum(p["net_usd"] for p in ledger if p["exit_bar"]<stamp)
            self.assertLessEqual(sum(p["reserved"] for p in active),balance*.0075+.01)

    def test_future_isolation(self):
        bars=self.bars[:750]
        other=bars[:525]+[replace(b,spread=10) for b in bars[525:]]
        a,b=compare(bars),compare(other)
        for name in a:
            self.assertEqual(a[name]["early"],b[name]["early"])
            self.assertEqual(b[name]["later"]["trades"],0)

    def test_broker(self):
        api=Mock()
        api.account_info.return_value=SimpleNamespace(server="Exness",login=1)
        api.symbol_info.return_value=SimpleNamespace(currency_base="XAU",currency_profit="USD",point=.01,trade_contract_size=100)
        api.copy_rates_from_pos.return_value=[dict(time=b.ts,open=b.o,high=b.h,low=b.l,close=b.c,spread=12)
                                             for b in self.bars[:750]]
        self.assertEqual(collect(api,"XAUUSD",750),self.bars[:750])
        api.order_send.assert_not_called()
        with self.assertRaises(ValueError):
            collect(api,"XAUUSD247",750)
        with self.assertRaises(ValueError):
            collect(api,"XAUUSD",1000)
