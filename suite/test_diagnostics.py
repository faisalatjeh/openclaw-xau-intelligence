import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock
import diagnostics as d


class Checks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.wire=Path(tmp.name)/"XauNews.txt"
        self.path=self.wire.with_name("CouncilCalendar.txt")
        self.head="9000;XAUUSD;9000;1;2\n"
        self.wire.write_text(self.head+"10500;cpi;;;;;1\n")
        self.api=Mock(ORDER_TYPE_BUY=0,ORDER_TYPE_SELL=1,TIMEFRAME_M5=5)
        self.a=NS(trade_mode=0,margin_free=500,equity=2000,leverage=2000000000)
        self.api.symbol_info.return_value=NS(trade_mode=4,volume_min=.01,volume_max=100,
            volume_step=.01,trade_tick_size=.01,digits=2)
        self.api.symbol_info_tick.return_value=NS(time=9000,bid=50000,ask=50002)
        self.api.copy_rates_from_pos.return_value=[
            dict(time=i*300,high=50000,low=49900) for i in range(6,30)]
        self.api.order_calc_margin.return_value=0
        self.api.order_calc_profit.side_effect=lambda a,s,v,p,l:-abs(l-p)*v

    def read(self):
        return d.inspect_demo(self.api,self.a,self.wire,9000)

    def tearDown(self):
        self.api.order_send.assert_not_called()

    def test_empty_vs_failure(self):
        for line,phrase in (("9000;0;0;0;0","Query OK"),("9000;-1;5401;0;0","failed"),
                            ("9000;2;0;1;1","unspecified"),("8900;0;0;0;0","Stale"),
                            ("9000;2;0;0;0","Incomplete"),("bad","Unreadable")):
            self.path.write_text(line)
            self.assertIn(phrase,d.probe(self.path,9000))

    def test_no_coverage(self):
        self.wire.write_text(self.head+"11000;history;;;;;H")
        self.assertIn("Calendar",self.read()["blocks"])
        self.assertIn("Stale",d.calendar_status(self.wire,9046))

    def test_blackout(self):
        self.wire.write_text(self.head+"9960;cpi;;;;;1")
        self.assertIn("blackout",self.read()["calendar"])

    def test_margin(self):
        for value in (None,-1,float("nan"),float("inf"),0,101):
            self.assertNotEqual(d.margin_reason(value,100,500),"Within 20% cap")
        self.assertEqual(d.margin_reason(100,100,500),"Within 20% cap")
        self.assertIn("extreme",self.read()["margin"]["SELL"])

    def test_risk(self):
        r=self.read()
        self.assertFalse(r["execution"])
        self.assertIn("All stops over budget",r["blocks"])
        for row,pct in zip(r["scenarios"],(.39,.6,1.2)):
            for side in ("BUY","SELL"):
                self.assertAlmostEqual(row[side],pct)
        self.assertEqual(self.api.order_calc_profit.call_count,6)

    def test_stale(self):
        self.api.symbol_info_tick.return_value.time=8989
        self.assertFalse(self.read()["scenarios"])

    def test_real(self):
        self.a.trade_mode=2
        self.assertIn("Demo only",self.read()["blocks"])
        self.api.order_calc_margin.assert_not_called()

    def test_gap(self):
        self.api.copy_rates_from_pos.return_value[0]["time"]=0
        self.assertFalse(self.read()["scenarios"])

    def test_bad_profit(self):
        self.api.order_calc_profit.side_effect=None
        self.api.order_calc_profit.return_value=None
        self.assertIn("Incomplete SL estimate",self.read()["blocks"])
