import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace as Obj
from lotcheck import inspect,valid_volume


class LotTests(unittest.TestCase):
    def setUp(self):
        self.api=Mock()
        self.account=Obj(login=101,server="Exness",trade_mode=0,currency="USD",margin_free=100)
        self.api.account_info.return_value=self.account
        self.spec=Obj(point=.01,volume_min=.01,volume_max=1,volume_step=.01,trade_mode=4)
        self.api.symbol_info.return_value=self.spec
        self.api.order_calc_margin.return_value=20

    def check_mode(self,mode):
        with patch("lotcheck.connect",return_value=(self.api,"Exness",.01)),patch(
                "lotcheck.quotes",return_value=Obj(ask=50002,bid=50000)):
            return inspect("BTCUSD",mode)

    def tearDown(self):
        self.api.order_send.assert_not_called()
        self.api.login.assert_not_called()

    def test_grid(self):
        for limits in ((.1,1,.01),(.01,.05,.01),(.01,1,.05),(.01,1,0)):
            self.assertFalse(valid_volume(*limits))
        self.assertTrue(valid_volume(.01,1,.01))

    def test_modes(self):
        for code,mode in ((0,"demo"),(2,"real")):
            self.account.trade_mode=code
            r=self.check_mode(mode)
            self.assertFalse(r["execution_allowed"])
            self.assertEqual(r["estimated_margin"],dict(BUY=20,SELL=20))
            self.assertNotIn("login",r)
            self.assertEqual(self.api.order_calc_margin.call_args.args[2],.06)

    def test_wrong_mode(self):
        with self.assertRaises(RuntimeError):
            self.check_mode("real")
        self.api.shutdown.assert_called_once()

    def test_changed(self):
        self.api.account_info.side_effect=[self.account,Obj(login=42,server="Exness",trade_mode=0)]
        with self.assertRaises(RuntimeError):
            self.check_mode("demo")

    def test_rejected(self):
        self.spec.volume_step=.1
        self.assertEqual(self.check_mode("demo")["status"],"HOLD")
        self.api.order_calc_margin.assert_not_called()

    def test_margin(self):
        self.api.order_calc_margin.side_effect=[None,200]
        self.assertEqual(self.check_mode("demo")["flags"],["BUY_unknown_margin","SELL_insufficient_margin"])
