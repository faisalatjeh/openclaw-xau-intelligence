import sqlite3
import unittest
from news import scan,empirical


class Tests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.at=1800000000

    def read(self,dt,data="nonfarm-payrolls;150;140;;;1",bid=2600,tick=None):
        t=self.at+dt
        text=f"{t};XAUUSD;{tick or t};{bid};{bid+.2}\n"
        text+="".join(f"{self.at};{row}\n" for row in data.splitlines())
        return scan(self.db,text,t)["events"][0]

    def test_before_after(self):
        pre=self.read(-5)
        self.assertEqual(pre["bias"],"SKENARIO")
        self.assertEqual(pre["items"][0]["above"],"TURUN")
        r=self.read(5,"nonfarm-payrolls;210;140;200;;1")
        self.assertEqual(r["bias"],"TURUN")
        self.assertEqual(r["items"][0]["forecast"],150)
        r=self.read(60,"nonfarm-payrolls;210;140;100;;1",2598)
        self.assertEqual(r["items"][0]["actual"],200)
        self.assertEqual(r["alignment"],"SEARAH")
        self.assertEqual(self.read(300,bid=2603)["alignment"],"BERLAWANAN")
        self.assertEqual(self.read(900,bid=2600)["alignment"],"DATAR")
        self.assertEqual(self.db.execute("SELECT count(*) FROM labels").fetchone()[0],9)

    def test_revision(self):
        self.read(-10)
        self.assertEqual(self.read(1,"nonfarm-payrolls;150;140;170;110;1")["bias"],"CAMPURAN")

    def test_unemployment(self):
        self.read(-5,"unemployment-rate;4;4;;;1")
        self.assertEqual(self.read(10,"unemployment-rate;4;4;4.2;;1")["bias"],"NAIK")

    def test_no_forecast_lock(self):
        self.assertEqual(self.read(2,"cpi-mm;0.2;0.3;0.4;;1")["bias"],"TANPA_SNAPSHOT_VALID")

    def test_early(self):
        self.assertEqual(self.read(-10,"cpi-mm;0.2;0.3;0.4;;1")["bias"],"TANPA_SNAPSHOT_VALID")

    def test_fed(self):
        self.assertEqual(self.read(-120,"fed-interest-rate-decision;4;4;;;1")["bias"],"FOMC_REVIEW")

    def test_partial_and_conflicting(self):
        self.read(-5,"cpi-mm;0.2;0.3;;;1\ncore-cpi-mm;0.2;0.3;;;1")
        self.assertEqual(self.read(1,"cpi-mm;0.2;0.3;0.3;;1\ncore-cpi-mm;0.2;0.3;;;1")["bias"],
                         "DATA_TIDAK_LENGKAP")
        self.assertEqual(self.read(3,"cpi-mm;0.2;0.3;0.3;;1\ncore-cpi-mm;0.2;0.3;0.1;;1")["bias"],
                         "CAMPURAN")

    def test_late(self):
        self.read(-5)
        r=self.read(65,"nonfarm-payrolls;150;140;200;;1",2590)
        self.assertNotIn("nonfarm-payrolls:TURUN",[x[0] for x in self.db.execute("SELECT pattern FROM labels")])
        self.assertEqual(r["history"]["nonfarm-payrolls"]["1m"]["n"],0)

    def test_no_interpolation(self):
        self.read(-5)
        self.assertFalse(self.read(85,bid=2604)["reaction_seconds"])

    def test_stale(self):
        with self.assertRaises(ValueError):
            scan(self.db,"100;XAUUSD;100;100;101",180)

    def test_history(self):
        self.assertEqual(empirical({"NAIK":29}),"SAMPEL_KURANG")
        self.assertEqual(empirical({"NAIK":17,"TURUN":13}),"TIDAK_JELAS")
        self.assertEqual(empirical({"TURUN":26,"NAIK":4}),"TURUN")
