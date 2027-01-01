import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import Future
from pathlib import Path
import monitor as m
import sources as src


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        m.setup(self.db)
        self.t=1800000000
        self.date=m.utc(self.t)[:10]

    def poll(self,dt,kind="CPI",bias="SKENARIO",moves=None):
        code={"CPI":"cpi-mm","PCE":"pce-price-index-mm","NFP":"nonfarm-payrolls","FOMC":"fomc-statement"}[kind]
        event=dict(utc=m.utc(self.t),bias=bias,items=[dict(code=code,actual=.2 if dt>=0 else None)],
                   cpi=dict(status="EKSPERIMENTAL",gold="TEKANAN_TURUN"),
                   nfp=dict(snapshots=[dict(lead_minutes=5,gold_hypothesis="NAIK")]),
                   fed=dict(context=dict(gold="TEKANAN_NAIK")),reaction_seconds=moves or {})
        r=dict(symbol="XAUUSD",execution=False,asof=self.t+dt,events=[event])
        with self.db:
            return m.process(self.db,r,self.t+dt)

    def test_dedup(self):
        for offset in (-86400,-3600,-900,-300,0):
            self.assertEqual(len(self.poll(offset)[1]),1)
            self.assertEqual(self.poll(offset+5)[1],[])
        self.assertEqual(len(m.summary(self.db,self.t+10,[],"OK")["alerts"]),4)

    def test_independent_scores(self):
        self.poll(-310)
        self.poll(5,bias="NAIK")
        self.poll(15,bias="TURUN")
        self.poll(65,moves={"60":dict(tick=self.t+62,direction="TURUN")})
        rows={r["phase"]:r for r in m.audit(self.db)}
        self.assertEqual(rows["PRA_5M"]["hits"],1)
        self.assertEqual(rows["PASCA_60D"]["opposite"],1)

    def test_late_and_missing(self):
        self.poll(60,"PCE","NAIK",{"60":dict(tick=self.t+60,direction="NAIK")})
        self.assertEqual(m.audit(self.db),[])
        with self.assertRaises(ValueError):
            m.process(self.db,dict(execution=False,asof=1),500)

    def test_nfp_and_fed(self):
        self.poll(-305,"NFP")
        self.poll(1,"FOMC","FOMC_REVIEW")
        for kind in ("NFP","FOMC"):
            self.poll(66,kind,moves={"60":dict(tick=self.t+65,direction="NETRAL")})
        self.assertEqual([v["flat"] for v in m.audit(self.db)],[1,1])

    def test_late_source_and_corrections(self):
        self.poll(2)
        for dt,value in [(10,.2),(11,.2),(100,.3)]:
            f=Future()
            f.set_result(dict(date=self.date,values={"cpi-mm":value}))
            m.capture(self.db,"CPI",f,self.t+dt)
        def get(dt):
            return m.summary(self.db,self.t+dt,[],"OK")["released"][0]["official"]
        self.assertEqual(get(5)["status"],"BELUM_COCOK")
        self.assertEqual(get(30)["checks"]["cpi-mm"],"COCOK")
        self.assertEqual(get(101)["changes"],1)
        self.assertEqual(get(101)["checks"]["cpi-mm"],"BERBEDA")

    def test_due_at_release(self):
        self.poll(1)
        self.assertTrue(m.due(self.db,"CPI",self.t-2,self.t+2,{"CPI"}))
        self.assertFalse(m.due(self.db,"CPI",self.t+1,self.t+2,{"CPI"}))

    def test_errors(self):
        f=Future()
        f.set_exception(OSError())
        m.capture(self.db,"PCE",f,self.t)
        out=m.summary(self.db,self.t,[],"<script>")
        self.assertEqual(out["official"]["PCE"]["error"],"OSError")
        with tempfile.TemporaryDirectory() as tmp:
            m.write(Path(tmp),out)
            self.assertNotIn("<script>",(Path(tmp)/"monitor.html").read_text(encoding="utf8"))
            self.assertFalse(json.loads((Path(tmp)/(self.date+".json")).read_text())["execution"])


class SourceTests(unittest.TestCase):
    header="8:30 a.m. (ET) Monday, February 3, 2025 "

    def test_payroll(self):
        for msg,expected in (("rose by 140,000 in January",140),("was essentially unchanged in May (-6,000)",-6),
                             ("declined by 18,000 in March",-18)):
            info=src.pull("NFP",lambda _:self.header+"Total nonfarm payroll employment "+msg)
            self.assertEqual(info["values"]["nonfarm-payrolls"],expected)

    def test_cpi(self):
        raw=self.header+"Consumer Price Index for All Urban Consumers (CPI-U) decreased 0.1 percent. The index for all items less food and energy rose 0.2 percent."
        self.assertEqual(src.pull("CPI",lambda _:raw)["values"],{"cpi-mm":-.1,"core-cpi-mm":.2})

    def test_pce(self):
        def fetch(url):
            if url.endswith("current-releases"):
                return '<a href="/news/2025/personal-income-and-outlays-january-2025">release</a>'
            return self.header+"From the preceding month, the PCE price index for January increased 0.2 percent. Excluding food and energy, the PCE price index increased 0.3 percent."
        self.assertEqual(src.pull("PCE",fetch)["values"]["core-pce-price-index-mm"],.3)

    def test_fed(self):
        def fetch(url):
            if url.endswith("calendars.htm"):
                return ''.join('<a href="/newsevents/pressreleases/monetary'+d+'a.htm">HTML</a>'
                               for d in ("20241218","20241107"))
            return "For release at 2:00 p.m. EST federal funds rate. "+("Inflation remains elevated." if "1218" in url else "")+" Voting for"
        self.assertEqual(src.pull("FOMC",fetch)["language"]["tone"],"HAWKISH")

    def test_origins_and_invalid(self):
        with self.assertRaises(ValueError):
            src.pull("PCE",lambda _:'<a href="https://example.org/news/2025/personal-income-and-outlays-june-2025">link</a>')
        with self.assertRaises(ValueError):
            src.pull("CPI",lambda _:"No release")
