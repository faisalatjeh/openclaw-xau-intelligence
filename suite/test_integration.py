from datetime import datetime, timezone
import json, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
import server
import setup_suite as setup


class Integration(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.skills=self.home/".openclaw"/"skills"
        api=self.api=Mock(DEAL_TYPE_BUY=0,DEAL_TYPE_SELL=1)
        api.account_info.return_value=NS(login=9999912,server="Exness-A",trade_mode=2,
            currency="USD",balance=1000,equity=1010,profit=10,margin_free=900)
        api.terminal_info.return_value=NS(connected=True,data_path=str(self.home))
        api.positions_get.return_value=[]
        api.history_deals_get.return_value=[
            NS(type=1,time=99999,symbol="BTCUSD",profit=10,swap=-1,commission=-2,fee=-1),
            NS(type=2,time=99999,profit=300), NS(type=0,time=1)]
        api.symbol_info_tick.return_value=NS(time=99999,bid=20,ask=21)
        api.copy_rates_from_pos.return_value=[dict(time=98100,open=15,high=25,low=13,close=20)]

    def snap(self):
        return server.snapshot(self.api,["BTCUSD","XAUUSD"],100000)[0]

    def test_data(self):
        s=self.snap()
        self.assertEqual(s["pnl"],{"BTCUSD":6})
        self.assertEqual(s["mode"],"Real")
        self.assertEqual(s["markets"][0]["bars"][0][-1],20)
        self.assertNotIn("9999912",json.dumps(s))
        self.api.order_send.assert_not_called()

    def test_stale(self):
        self.api.symbol_info_tick.return_value.time-=60
        self.api.history_deals_get.return_value=None
        self.api.positions_get.return_value=None
        s=self.snap()
        self.assertIsNone(s["pnl"])
        self.assertIsNone(s["positions"])
        self.assertNotIn("bid",s["markets"][0])

    def test_changed(self):
        self.api.account_info.side_effect=[self.api.account_info.return_value,
            NS(login=10,server="Exness-A",trade_mode=2)]
        with self.assertRaises(RuntimeError):
            self.snap()

    def test_disconnected(self):
        self.api.terminal_info.return_value.connected=False
        with self.assertRaises(RuntimeError):
            self.snap()

    def test_conflict(self):
        old=self.skills/"xau-news"
        old.mkdir(parents=True)
        (old/"SKILL.md").write_text("preserved")
        with self.assertRaises(FileExistsError):
            setup.install(self.home,True)
        self.assertEqual((old/"SKILL.md").read_text(),"preserved")
        self.assertFalse((self.home/setup.APP).exists())
        self.assertFalse((self.skills/"openclaw-btc-mt5").exists())

    def test_install_and_analyze(self):
        app=setup.install(self.home,True)
        self.assertTrue((app/"index.html").exists())
        self.assertEqual(len(list(self.skills.glob("*/SKILL.md"))),3)
        for i,(folder,script,example) in enumerate([
                ("openclaw-btc-mt5","btc.py","--sample"),
                ("openclaw-xau-intelligence","intelligence.py","--example")]):
            raw=subprocess.check_output([sys.executable,script,example,"--council"],cwd=self.skills/folder)
            with patch.object(server,"run",return_value=raw):
                review=server.review(i,["BTCUSD","XAUUSD"][i])
                self.assertIn("H1",review["frames"])
                self.assertEqual(review["side"],"WAIT")

    def test_news_from_installed_monitor(self):
        setup.install(self.home,True)
        wire=self.home/"XauNews.txt"
        now=int(time.time())
        wire.write_text(f"{now};XAUUSD;{now};2600;2600.2\n{now+900};cpi-mm;0.3;0.2;;;1\n")
        with patch.dict(os.environ,HOME=str(self.home),USERPROFILE=str(self.home)),patch.object(
                server,"SKILLS",self.skills),patch.object(server,"NEWS",self.home/".xau-news"/"monitor"):
            items=server.observer(wire,"XAUUSD",False)
            self.assertEqual(items[0]["forecast"],0.3)
            self.assertIsNone(items[0]["actual"])

    def test_http_in_memory(self):
        import io
        for path,host,status in [("/", "127.0.0.1:8787", 200),("/snapshot","127.0.0.1:8787",200),
                                 ("/server.py","127.0.0.1:8787",404),("/snapshot","bad.example",403)]:
            req=Mock()
            req.makefile.return_value=io.BytesIO(f"GET {path} HTTP/1.0\r\nHost: {host}\r\n\r\n".encode())
            server.Handler(req,("127.0.0.1",42000),NS(server_port=8787))
            raw=b"".join(bytes(call.args[0]) for call in req.sendall.call_args_list)
            self.assertIn(str(status).encode(),raw.splitlines()[0])
            if status==200:
                self.assertIn(b"Cache-Control: no-store",raw)
                self.assertIn(b"Intelligence Core" if path=="/" else b"asof",raw)

    def test_news_guards(self):
        r=dict(symbol="XAUUSD",utc=datetime.fromtimestamp(1000,timezone.utc).isoformat(),
               seen=900,items=[dict(code="cpi-mm",actual=1)])
        d=dict(execution=False,observer="OK",upcoming=[r],released=[])
        self.assertEqual(server.calendar(d,"XAUUSD",960),[])
        self.assertEqual(server.calendar(d,"XAUUSDm",901),[])
        self.assertIsNone(server.calendar(d,"XAUUSD",901)[0]["actual"])
