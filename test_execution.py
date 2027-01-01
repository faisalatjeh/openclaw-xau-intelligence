import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Obj

import broker
import council
import execute_mt5 as live
import test_broker


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"test.db"
        b=self.b=test_broker.BrokerTests()
        b.setUp()
        self.api=b.api
        self.api.configure_mock(TRADE_ACTION_DEAL=1,ORDER_FILLING_FOK=0,ORDER_TIME_GTC=0,
                                SYMBOL_TRADE_EXECUTION_MARKET=2,TRADE_RETCODE_DONE=10009)
        b.spec.filling_mode=1
        b.spec.trade_exemode=2
        b.spec.digits=2
        self.api.terminal_info.return_value=Obj(connected=True,trade_allowed=True,tradeapi_disabled=False)
        self.api.order_check.return_value=Obj(retcode=0)
        self.api.order_send.side_effect=self.fill
        self.prepare("demo")

    def prepare(self,mode,side="BUY"):
        self.b.account.trade_mode=0 if mode=="demo" else 2
        self.pin=broker.identity(self.api)[0]
        self.ctx=dict(stamp=600,stream=council.digest([self.pin,"XAUUSD"]))
        self.result=self.b.full(mode,side,fixed=True)

    def fill(self,r):
        assert r["volume"]==.06 and r["sl"] and r["tp"] and "price" not in r
        position=Obj(ticket=11,symbol="XAUUSD",volume=.06,price_open=100,
                     type=r["type"],sl=r["sl"],tp=r["tp"])
        self.api.positions_get.return_value=(position,)
        return Obj(retcode=10009,deal=11,order=10,volume=.06)

    def send(self,t=601):
        return live.submit(self.api,self.pin,self.result,self.ctx,self.path,lambda:t)

    def test_demo(self):
        self.assertEqual(self.send(),"FILLED")
        self.api.positions_get.return_value=()
        self.assertEqual(self.send(),"DUPLICATE")
        self.api.order_send.assert_called_once()
        self.api.login.assert_not_called()

    def test_real_sell_mock(self):
        self.prepare("real","SELL")
        self.assertEqual(self.send(),"FILLED")
        self.assertEqual(self.api.order_send.call_args.args[0]["type"],1)

    def test_changed_account(self):
        self.b.account.login+=1
        with self.assertRaises(RuntimeError):
            self.send()
        self.api.order_send.assert_not_called()

    def test_expired_and_stop(self):
        self.assertEqual(self.send(660),"HOLD")
        (self.path.parent/live.STOP.name).touch()
        self.assertEqual(self.send(),"HOLD")
        self.api.order_send.assert_not_called()

    def test_missing_vote(self):
        self.result["council"]["challenges"].pop("bull")
        self.assertEqual(self.send(),"HOLD")
        self.api.order_send.assert_not_called()

    def test_invalid_lot(self):
        self.b.spec.volume_min=.1
        self.prepare("demo")
        self.assertEqual(self.send(),"HOLD")
        self.api.order_send.assert_not_called()

    def test_existing_position(self):
        self.api.positions_get.return_value=(self.b.gold,)
        self.assertEqual(self.send(),"CONDITIONS_CHANGED")
        self.api.order_send.assert_not_called()

    def test_check_rejected(self):
        self.api.order_check.return_value=Obj(retcode=1)
        self.assertEqual(self.send(),"CHECK_REJECTED")
        self.api.order_send.assert_not_called()

    def test_unknown_result_latches(self):
        self.api.order_send.side_effect=lambda req:None
        with self.assertRaisesRegex(RuntimeError,"Unknown"):
            self.send()
        with self.assertRaisesRegex(RuntimeError,"Unresolved"):
            self.send()
        self.api.order_send.assert_called_once()

    def test_unprotected_latches(self):
        def unsafe(r):
            result=self.fill(r)
            self.api.positions_get.return_value[0].sl=0
            return result
        self.api.order_send.side_effect=unsafe
        with self.assertRaisesRegex(RuntimeError,"unverified"):
            self.send()
        self.api.order_send.assert_called_once()

    def test_unsupported_fill(self):
        self.b.spec.filling_mode=2
        self.assertEqual(self.send(),"FOK_UNAVAILABLE")
        self.api.order_send.assert_not_called()
