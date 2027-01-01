import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from types import SimpleNamespace
from orchestrator import update,cycle
from test_management import idea
from xau import Candle
from forward import summary


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"test.db"
        self.plan=dict(idea(),created=300)
        self.result=dict(status="PAPER_CHECK_ONLY",flags=[],execution=False,
                         council=dict(snapshot="a",chief=dict(plan=self.plan)),
                         estimate=dict(lots=.01),symbol="XAUUSD",account_type="demo")
        self.overlay=Mock()
        self.overlay.apply.return_value={"frames":{"M1":{"status":"OK"}}}
        self.overlay.cancel.return_value=False

    def tick(self,t,skip=None,stream="one",high=101):
        bars=[Candle(i,99.9,high if i==t-60 else 101,99,100,.1)
              for i in range(240,t,60) if i!=skip]
        history=Mock(rows={"M1":bars})
        ctx=dict(stream=stream,data={},stamp=t)
        with patch("orchestrator.History",return_value=history),patch("orchestrator.time.time",return_value=t),patch(
                "orchestrator.decide",return_value=dict(blockers=[],candidates=[self.plan])):
            return update(self.path,"tick",ctx,self.result,self.overlay)

    def test_duplicate_restart_and_exit(self):
        first=self.tick(300)
        self.assertEqual(first["journal"],self.tick(300)["journal"])
        self.assertNotIn("fill",self.tick(360)["position"])
        self.assertEqual(self.tick(420)["position"]["fill"],100)
        self.assertEqual(self.tick(480,high=105)["last_events"][0][1],"TP")
        self.assertIsNone(update(self.path,"status")["position"])
        self.assertEqual(summary(self.path)[0]["n"],1)
        self.assertEqual(summary(self.path)[0]["wins"],1)

    def test_gap_and_account(self):
        original=self.tick(300)
        with self.assertRaisesRegex(ValueError,"gap"):
            self.tick(480,skip=360)
        with self.assertRaisesRegex(ValueError,"Account"):
            self.tick(360,stream="two")
        self.assertEqual(original,update(self.path,"status"))

    def test_stop(self):
        self.tick(300)
        self.assertIsNone(update(self.path,"stop")["position"])
        self.assertTrue(self.tick(300)["stopped"])
        update(self.path,"resume")
        self.assertIsNone(self.tick(300)["position"])

    def test_filled_stop(self):
        self.tick(300)
        self.tick(420)
        self.assertIn("fill",update(self.path,"stop")["position"])
        update(self.path,"resume")
        self.assertIn("fill",self.tick(480)["position"])

    def test_veto(self):
        self.tick(300)
        self.overlay.cancel.return_value=True
        self.assertIsNone(self.tick(360)["position"])

    def test_expiry(self):
        self.plan.update(kind="LIMIT",price=98.5)
        self.tick(300)
        self.assertEqual(self.tick(420)["last_events"][0][1],"EXPIRED")

    def test_example_and_error(self):
        self.assertEqual(cycle(SimpleNamespace(example=True),self.path)["status"],"HOLD")
        update(self.path,"tick",error="<bad>")
        self.assertIn("&lt;bad&gt;",self.path.with_name("dashboard.html").read_text(encoding="utf8"))
        self.assertEqual(self.path.with_name("request.json").read_text(),"{}")
