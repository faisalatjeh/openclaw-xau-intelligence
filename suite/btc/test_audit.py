import unittest
from dataclasses import replace
from types import SimpleNamespace as Obj
from unittest.mock import Mock, patch
from btc import fixture
from audit import report, snapshot


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.bars=fixture()
        self.broker=dict(demo=True,hedging=True,full_trade_mode=True,spread=5,
                         stop_gap=1,tick_size=.01,requested=2400)

    def test_sample(self):
        r=report(self.bars,1,0)
        self.assertEqual(r["status"],"HOLD")
        self.assertIn("offline_no_broker",r["flags"])
        self.assertIn("stress_unstable",r["flags"])
        self.assertEqual(r["p95_spread"],5)

    def test_gaps(self):
        self.bars[5]=replace(self.bars[5],spread=0)
        del self.bars[10:13]
        r=report(self.bars,1,0,self.broker)
        self.assertEqual(r["missing_m5"],3)
        self.assertEqual(r["zero_spreads"],1)
        self.assertIn("partial_history",r["flags"])
        self.assertIsNone(r["adaptive_windows_summary"])

    def test_short(self):
        r=report([replace(b,spread=0) for b in self.bars[:300]],1,2)
        self.assertIsNone(r["median_spread"])
        self.assertIn("short_history",r["flags"])
        self.assertEqual(r["assumed_roundtrip_ex_spread"],4)

    @patch("audit.validate")
    def test_demo_only(self,validate):
        good=dict(trades=30,net_r=1,positive_windows=2)
        validate.return_value=dict(summary=dict(adaptive=dict(test=good,stress=good)))
        r=report(self.bars,1,0,self.broker)
        self.assertEqual(r["status"],"DEMO_REVIEW_ONLY")
        self.assertFalse(r["execution_allowed"])
        for key in ("demo","hedging","full_trade_mode"):
            r=report(self.bars,1,0,dict(self.broker,**{key:False}))
            self.assertIn("requires_"+key,r["flags"])
        r=report(self.bars,1,0,dict(self.broker,spread=500))
        self.assertIn("quote_spread_high",r["flags"])
        self.assertIn("scalp_stop_clearance",r["flags"])

    def read(self,age=0,changed=False,step=.01):
        api=Mock()
        self.addCleanup(api.shutdown.assert_called_once)
        now=self.bars[-1].time+301
        account=Obj(login=1234567,server="Exness",trade_mode=0,margin_mode=2)
        api.account_info.side_effect=[account]*3+[Obj(login=99) if changed else account]
        api.terminal_info.return_value=Obj(connected=True)
        api.symbol_info_tick.return_value=Obj(time=now-age,bid=50000,ask=50005)
        api.symbol_info.return_value=Obj(point=.01,trade_tick_size=.01,volume_min=.01,
            volume_max=5,volume_step=step,trade_contract_size=1,trade_stops_level=20,trade_mode=4)
        api.copy_rates_from_pos.return_value=[dict(vars(b),spread=500) for b in self.bars]
        with patch("feed.connect",return_value=(api,"Exness",.01)),patch("feed.time.time",return_value=now):
            return snapshot("BTCUSD",2400)

    def test_snapshot(self):
        bars,src,b=self.read()
        self.assertEqual(bars,self.bars)
        self.assertTrue(b["demo"] and b["hedging"] and b["full_trade_mode"])
        self.assertAlmostEqual(b["stop_gap"],.2)
        self.assertNotIn("login",b)

    def test_stale(self):
        with self.assertRaisesRegex(RuntimeError,"stale"):
            self.read(age=31)

    def test_account_changed(self):
        with self.assertRaisesRegex(RuntimeError,"changed"):
            self.read(changed=True)

    def test_invalid_spec(self):
        with self.assertRaisesRegex(RuntimeError,"contract"):
            self.read(step=0)
