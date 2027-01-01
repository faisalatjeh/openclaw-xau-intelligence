import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import Mock,patch

from broker import contract,estimate,inspect,once,lot_floor
from test_council import packet,rounds
from xau import Candle


class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.api=Mock(ORDER_TYPE_BUY=0,ORDER_TYPE_SELL=1)
        self.account=Obj(login=112358,server="Exness-Trial",trade_mode=0,currency="USD",
                         equity=10000.,margin_free=5000.,trade_allowed=True,trade_expert=True)
        self.spec=Obj(currency_base="XAU",currency_profit="USD",trade_contract_size=100,
                      visible=True,point=.01,trade_tick_size=.01,volume_min=.01,volume_step=.01,
                      volume_max=1.,trade_mode=4,trade_stops_level=5,order_mode=55)
        self.tick=Obj(bid=99.9,ask=100.,time=600)
        self.api.terminal_info.return_value=Obj(connected=True)
        self.api.account_info.return_value=self.account
        self.api.symbol_info.return_value=self.spec
        self.api.symbol_info_tick.return_value=self.tick
        self.api.positions_get.return_value=()
        self.api.orders_get.return_value=()
        self.api.order_calc_profit.side_effect=lambda action,symbol,lots,start,end: (
                (end-start)*lots*100*(1 if action==0 else -1))
        self.api.order_calc_margin.return_value=110
        self.gold=Obj(ticket=123,symbol="XAUUSDm",type=0,volume=.1,volume_current=.1,
                      price_open=101.,sl=90.,tp=110.)

    def tearDown(self):
        self.api.order_send.assert_not_called()
        self.api.login.assert_not_called()
        self.api.symbol_select.assert_not_called()

    def basic(self,mode="demo"):
        return inspect(self.api,"XAUUSD",mode,clock=lambda:600)

    def full(self,mode="demo",side="BUY",ready=True,**options):
        r=packet(side)
        a,b=rounds(r,"MT5_XAUUSD") if ready else (None,None)
        data={"M1":[Candle(540,99,101,98,99.9,.1)]}
        overlay=Mock()
        overlay.apply.return_value={k:v for k,v in r.items() if k!="decision"}
        with patch("broker.terminal",return_value=(data,600)),patch("broker.analyze"):
            return inspect(self.api,"XAUUSD",mode,overlay,a,b,clock=lambda:600,**options)

    def calc(self,**params):
        p=dict(packet()["decision"]["plan"],**params)
        return estimate(self.api,"XAUUSD",self.account,contract(self.api,"XAUUSD"),
                        self.tick,p,.1,.05,.0025)

    def test_basic(self):
        r=self.basic()
        self.assertEqual(r["status"],"HOLD")
        self.assertNotIn("112358",json.dumps(r))
        self.assertNotIn("Exness-Trial",json.dumps(r))

    def test_real_and_demo(self):
        for mode,code in (("demo",0),("real",2)):
            self.account.trade_mode=code
            for side in ("BUY","SELL"):
                r=self.full(mode,side)
                self.assertEqual(r["status"],"PAPER_CHECK_ONLY")
                self.assertFalse(r["execution"])
                self.assertLessEqual(r["estimate"]["estimated_loss"],25)
                self.assertGreaterEqual(r["estimate"]["stress_rr"],1.25)

    def test_file_rounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ctx={}
            def poll():
                return self.full(ready=False,context=ctx,inbox=root)
            key=poll()["council"]["snapshot"]
            self.assertEqual(ctx["stamp"],600)
            a,b=rounds(packet(),"MT5_XAUUSD")
            first=root/(key+".first.json")
            first.write_text("!")
            self.assertIn("invalid_review_file",poll()["flags"])
            first.write_text(json.dumps(a))
            self.assertEqual(poll()["status"],"HOLD")
            (root/(key+".second.json")).write_text(json.dumps(b))
            self.assertEqual(poll()["status"],"PAPER_CHECK_ONLY")

    def test_wrong_account(self):
        with self.assertRaises(RuntimeError):
            self.basic("real")
        self.account.trade_mode=1
        with self.assertRaises(RuntimeError):
            self.basic()

    def test_account_switch(self):
        self.api.account_info.side_effect=[self.account,Obj(**dict(vars(self.account),login=100))]
        with self.assertRaisesRegex(RuntimeError,"changed"):
            self.full()

    def test_disconnect(self):
        self.api.terminal_info.return_value.connected=False
        with self.assertRaisesRegex(RuntimeError,"disconnected"):
            self.basic()

    def test_bad_ticks(self):
        for t in (580,605):
            self.tick.time=t
            with self.assertRaisesRegex(RuntimeError,"stale"):
                self.basic()

    def test_price_change(self):
        self.api.symbol_info_tick.side_effect=[self.tick,self.tick,Obj(bid=100,ask=100.1,time=600)]
        r=self.full()
        self.assertIn("quote_changed",r["flags"])
        self.assertIsNone(r["estimate"])

    def test_occupied(self):
        self.api.positions_get.return_value=(self.gold,)
        self.api.orders_get.return_value=(self.gold,)
        r=self.full()
        self.assertIn("existing_gold_position",r["flags"])
        self.assertIn("existing_gold_order",r["flags"])
        self.api.order_calc_profit.assert_not_called()

    def test_inventory_changed(self):
        self.api.orders_get.side_effect=[(),(self.gold,)]
        self.assertIn("inventory_changed",self.full()["flags"])

    def test_missing_inventory(self):
        self.api.positions_get.return_value=None
        with self.assertRaises(RuntimeError):
            self.basic()

    def test_incomplete_council(self):
        self.assertIn("initial_incomplete",self.full(ready=False)["flags"])
        self.api.order_calc_margin.assert_not_called()

    def test_budget(self):
        self.account.equity=10
        self.assertIn("minimum_lot_over_budget",self.calc()[1])

    def test_volume_step(self):
        s=dict(min_lot=.05,max_lot=3.,lot_step=.05)
        self.assertEqual(lot_floor(24.99,5,s),.20)
        self.assertEqual(lot_floor(5000,5,s),3.)

    def test_margin(self):
        for v in (None,0,float("nan"),1100):
            self.api.order_calc_margin.return_value=v
            self.assertIn("margin_limit_or_unavailable",self.calc()[1])

    def test_invalid_contract(self):
        self.spec.trade_tick_size=0
        with self.assertRaises(RuntimeError):
            self.basic()

    def test_levels_and_order_type(self):
        self.assertIn("price_off_grid",self.calc(sl=98.123)[1])
        self.assertIn("pending_trigger_invalid",self.calc(kind="LIMIT",price=100.1)[1])
        self.assertIn("pending_trigger_invalid",self.calc(kind="STOP",price=99.5)[1])
        self.assertIn("stop_distance",self.calc(sl=99.9)[1])
        self.assertIn("stress_rr",self.calc(tp=102.8)[1])
        self.spec.order_mode=1
        self.assertIn("symbol_permissions",self.calc()[1])

    def test_budget_change(self):
        self.api.account_info.side_effect=[self.account,Obj(**dict(vars(self.account),margin_free=100))]
        result=self.full()
        self.assertIn("budget_changed",result["flags"])
        self.assertIsNone(result["estimate"])

    def test_loss_unknown(self):
        self.api.order_calc_profit.side_effect=None
        self.api.order_calc_profit.return_value=None
        self.assertIn("loss_estimate_failed",self.calc()[1])

    def test_limits_and_stops(self):
        for kind,price in (("LIMIT",99.5),("STOP",100.3)):
            result,flags=self.calc(kind=kind,price=price,tp=106)
            self.assertFalse(flags)
            self.assertEqual(result["reference"],price)

    def test_repeat(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"checks.sqlite3"
            self.assertEqual(once(self.basic(),path)["status"],"HOLD")
            self.assertFalse(path.exists())
            r=self.full()
            self.assertEqual(once(r,path)["status"],"PAPER_CHECK_ONLY")
            self.assertEqual(once(r,path)["flags"],["duplicate_paper_case"])
