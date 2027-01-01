import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import Mock,patch
import panel
import monitor


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.t=1800000000
        self.row=dict(symbol="XAUUSD",kind="CPI",utc=datetime.fromtimestamp(self.t,timezone.utc).isoformat(),
                      bias="SKENARIO",items=[dict(code="cpi-mm",forecast=.2,actual=None)],
                      seen=self.t-300,details=dict(status="EKSPERIMENTAL",gold="TEKANAN_NAIK"),
                      moves={},history={})
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        monitor.setup(self.db)
        self.report=dict(released=[],upcoming=[self.row])

    def read(self):
        return panel.assess(self.row,self.row["seen"])

    def released(self):
        self.row.update(seen=self.t+65,bias="TURUN",moves={"60":dict(tick=self.t+61,direction="TURUN")})
        self.row["items"][0]["actual"]=.4

    def test_phase_change(self):
        self.assertEqual(self.read()["chief"]["verdict"],"BULLISH")
        self.released()
        self.assertEqual(self.read()["chief"]["verdict"],"BEARISH")
        self.assertNotIn("forecast",self.read()["bullish"])
        self.row["moves"]["60"]["direction"]="NAIK"
        self.assertEqual(self.read()["chief"]["verdict"],"CAMPURAN")

    def test_bad_calendar(self):
        self.released()
        self.row["official"]=dict(checks={"cpi-mm":"BERBEDA"})
        self.assertEqual(self.read()["chief"]["reason"],"SUMBER_BERBEDA")
        self.row["official"]=None
        self.row["overlap"]=True
        self.assertEqual(self.read()["chief"]["verdict"],"TUNGGU")

    def test_stale(self):
        self.assertEqual(panel.assess(self.row,self.t)["chief"]["verdict"],"TUNGGU")
        self.row["items"][0]["actual"]=.2
        self.assertEqual(self.read()["chief"]["reason"],"DATA_TERLALU_AWAL")

    def test_history(self):
        stats={"historical_skew":"TURUN","n":29}
        self.row["history"]={"cpi-mm":{"5m":stats}}
        self.assertEqual(self.read()["chief"]["verdict"],"BULLISH")
        stats["n"]=30
        self.assertEqual(self.read()["chief"]["verdict"],"CAMPURAN")
        self.row["details"]=None
        self.assertEqual(self.read()["chief"]["verdict"],"TUNGGU")

    def test_distinct_products(self):
        self.row.update(kind="PCE",details=None)
        self.assertEqual(self.read()["chief"]["verdict"],"TUNGGU")
        self.row.update(kind="NFP",details={"snapshots":[dict(status="EKSPERIMENTAL",gold_hypothesis="NAIK")]})
        self.assertEqual(self.read()["chief"]["verdict"],"TUNGGU")
        self.row["details"]["snapshots"][0]["status"]="HIPOTESIS_NFP"
        self.assertEqual(self.read()["chief"]["verdict"],"BULLISH")
        self.released()
        self.row.update(kind="FOMC",bias="FOMC_REVIEW",
                        details=dict(context=dict(gold="TEKANAN_TURUN",tone="HAWKISH")))
        self.assertEqual(self.read()["chief"]["verdict"],"BEARISH")

    def responder(self,route,body,deadline):
        if route=="/api/show":
            return {"details":{"format":"gguf"}}
        basis=body["format"]["properties"]["basis"]["enum"][0]
        return dict(done=True,response=json.dumps(dict(view="BULLISH",basis=basis,reason="Uji saja")))

    def test_model_protocol(self):
        api=Mock(side_effect=self.responder)
        answers=panel.review("demo:1b",self.read(),api)
        self.assertEqual(list(answers),list(panel.ROLES))
        self.assertEqual(api.call_count,7)
        self.assertIn('"reviews"',api.call_args.args[1]["prompt"])
        self.assertEqual(panel.final(self.read(),answers),"BULLISH")
        answers["chief"]["view"]="BEARISH"
        self.assertEqual(panel.final(self.read(),answers),"CAMPURAN")
        self.row["bias"]="DATA_TIDAK_LENGKAP"
        self.assertEqual(panel.final(self.read(),answers),"TUNGGU")

    def test_no_redirect_or_remote(self):
        with patch("panel.HTTPConnection") as client:
            client.return_value.getresponse.return_value.status=302
            with self.assertRaises(ValueError):
                panel.review("demo",self.read())
            self.assertEqual(client.call_args.args,("127.0.0.1",11434))
        for model in ("test-cloud","https://host/test"):
            with self.assertRaises(ValueError):
                panel.review(model,self.read(),self.responder)
        with self.assertRaises(ValueError):
            panel.review("alias",self.read(),lambda *a:dict(remote_host="external"))

    def test_invalid_model_output(self):
        def invalid(route,body,deadline):
            if route=="/api/show":
                return self.responder(route,body,deadline)
            return dict(done=True,response='{"view":"BULLISH"}')
        with self.assertRaises(ValueError):
            panel.review("demo",self.read(),invalid)

    def test_local_cache(self):
        now=self.row["seen"]
        ans=panel.review("demo",self.read(),self.responder)
        with patch("panel.time.time",return_value=now),patch("panel.review",return_value=ans) as call,ThreadPoolExecutor(1) as pool:
            def refresh():
                panel.attach(self.db,self.report,now,"demo",pool,wait=True)
            refresh()
            refresh()
            self.assertEqual(call.call_count,1)
            self.assertEqual(self.row["panel"]["verdict"],"BULLISH")
            self.row["items"][0]["forecast"]=.3
            refresh()
            self.assertEqual(call.call_count,2)

    def test_failure(self):
        with patch("panel.review",side_effect=TimeoutError),ThreadPoolExecutor(1) as pool:
            panel.attach(self.db,self.report,self.row["seen"],"demo",pool,wait=True)
            self.assertEqual(self.row["panel"]["verdict"],"TUNGGU")
            self.assertNotIn("answers",self.row["panel"])

    def test_rules_no_http(self):
        with patch("panel.HTTPConnection") as client:
            panel.attach(self.db,self.report,self.row["seen"])
            self.assertEqual(self.row["panel"]["mode"],"ATURAN")
            client.assert_not_called()

    def test_audit_separation(self):
        panel.attach(self.db,self.report,self.row["seen"])
        for _ in range(2):
            monitor.record_panel(self.db,self.report,self.row["seen"])
        self.assertEqual(self.db.execute("SELECT phase,direction FROM outlook").fetchall(),
                         [("PANEL_ATURAN_PRA_5M","NAIK")])
        self.db.execute("INSERT INTO outcomes VALUES(?,?,?,?,?)",("XAUUSD",self.t,"CPI",60,"TURUN"))
        self.assertEqual(monitor.audit(self.db)[0]["opposite"],1)

    def test_stale_price_and_inactive_observer(self):
        self.row["fresh_tick"]=False
        self.assertEqual(self.read()["chief"]["verdict"],"TUNGGU")
        self.row["fresh_tick"]=True
        self.report["observer"]="KALENDER TIDAK TERSEDIA"
        panel.attach(self.db,self.report,self.row["seen"])
        self.assertEqual(self.row["panel"]["verdict"],"TUNGGU")

    def test_refresh_without_waiting(self):
        from concurrent.futures import Future
        future=Future()
        pool=Mock()
        pool.submit.return_value=future
        pending={}
        panel.attach(self.db,self.report,self.row["seen"],"demo",pool,pending)
        self.assertEqual(self.row["panel"]["status"],"MENUNGGU_MODEL")
        future.set_result(panel.review("demo",self.read(),self.responder))
        self.row["items"][0]["forecast"]=.5
        with patch("panel.time.time",return_value=self.row["seen"]):
            panel.attach(self.db,self.report,self.row["seen"],"demo",pool,pending)
        self.assertEqual(self.row["panel"]["verdict"],"TUNGGU")
        self.assertEqual(pool.submit.call_count,2)

    def test_output_escaped(self):
        panel.attach(self.db,self.report,self.row["seen"])
        self.row["panel"]["answers"]={"chief":dict(view="TUNGGU",reason="<script>")}
        with tempfile.TemporaryDirectory() as tmp:
            report=monitor.summary(self.db,self.row["seen"],[self.row],"OK")
            monitor.write(Path(tmp),report)
            text=(Path(tmp)/"monitor.html").read_text(encoding="utf8")
            self.assertNotIn("<script>",text)
            self.assertIn("&lt;script&gt;",text)
