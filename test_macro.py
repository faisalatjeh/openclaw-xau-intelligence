import unittest
from unittest.mock import patch
from types import SimpleNamespace
from macro import Overlay, sample, Series
from decision import decide, compare
from intelligence import example
from management import phase
from test_decision import frame
from test_management import idea
from xau import Candle

T=1739534400


def fixture():
    return dict(calendar=[dict(known=T-7200,until=T+7200,events=[])],
                dxy=[dict(observed=T-3600,known=T-3600,value=100),dict(observed=T,known=T,value=100.10)],
                us10y=[dict(observed=T-3600,known=T-3600,value=4),dict(observed=T,known=T,value=4.02)])


class MacroTests(unittest.TestCase):
    def test_direction(self):
        data=fixture()
        r=Overlay(data).report(T)
        self.assertEqual(r["bias"],"SELL")
        self.assertEqual(r["quotes"]["us10y"]["change_bp"],2)
        data["us10y"][-1]["value"]=3.98
        self.assertEqual(Overlay(data).report(T)["bias"],"NEUTRAL")
        data["dxy"][-1]["value"]=99.9
        self.assertEqual(Overlay(data).report(T)["bias"],"BUY")

    def test_late_release(self):
        d=fixture()
        d["us10y"][-1]["known"]=T+5
        self.assertIn("us10y_missing_or_stale",Overlay(d).report(T)["flags"])
        self.assertEqual(Overlay(d).report(T+5)["bias"],"SELL")

    def test_revision(self):
        d=fixture()
        before=Overlay(d).report(T)
        d["us10y"].append(dict(observed=T,known=T+2,value=3.9))
        self.assertEqual(Overlay(d).report(T),before)
        self.assertEqual(Overlay(d).report(T+2)["bias"],"NEUTRAL")

    def test_calendar_change(self):
        d=fixture()
        d["calendar"].append(dict(known=T+1,until=T+7200,events=[dict(at=T+60,type="PCE")]))
        self.assertFalse(Overlay(d).report(T)["flags"])
        self.assertIn("PCE_before",Overlay(d).report(T+1)["flags"])

    def test_boundaries(self):
        for name in ("NFP","PCE","CPI","FOMC","FOMC_PRESS"):
            d=fixture()
            d["calendar"][0]["events"]=[dict(type=name,at=T)]
            overlay=Overlay(d)
            for seconds,phase_name in ((-1801,None),(-1800,"before"),(-1,"before"),
                                      (0,"after"),(899,"after"),(900,"recheck"),(3600,None)):
                matches=overlay.report(T+seconds)["events"]
                self.assertEqual(matches[0]["phase"] if matches else None,phase_name)

    def test_recheck(self):
        d=fixture()
        d["calendar"][0]["events"]=[dict(type="CPI",at=T-900)]
        stable=dict(status="OK",range_ratio=1,spread_ratio=.1,regime="RANGE")
        f=dict(M1=stable,M5=dict(stable,regime="SHOCK"))
        self.assertIn("post_news_M5",Overlay(d).report(T,f)["flags"])
        self.assertFalse(Overlay(d).report(T,dict(f,M5=stable))["flags"])

    def test_stale(self):
        self.assertTrue(Overlay(fixture()).report(T+901)["flags"])
        d=fixture()
        d["calendar"][0]["until"]=T+1799
        self.assertIn("calendar_coverage",Overlay(d).report(T)["flags"])
        d["calendar"]=[]
        self.assertIn("calendar_unavailable",Overlay(d).report(T)["flags"])

    def test_bad_data(self):
        for row in (dict(known=T,observed=T+1,value=10),dict(known=T,observed=T,value=float("nan"))):
            with self.assertRaises(ValueError):
                Series([row],"dxy")
        with self.assertRaises(ValueError):
            Series(fixture()["dxy"][::-1],"dxy")

    def test_veto(self):
        frames={k:frame() for k in ("M1","M5","M15","H1","H4","D1")}
        market=dict(asof_utc=T,flags=[],frames=frames,status="RESEARCH_ONLY")
        bar=Candle(T-60,99,101,98,99.9,.1)
        self.assertEqual(decide(market,bar)["side"],"BUY")
        filtered=decide(Overlay(fixture()).apply(market),bar)
        self.assertEqual(filtered["side"],"WAIT")
        self.assertIn("macro_conflict",filtered["candidates"][0]["blockers"])

    def test_pending_only(self):
        overlay=Overlay(fixture())
        self.assertTrue(overlay.cancel(dict(side="BUY"),T))
        self.assertFalse(overlay.cancel(dict(side="SELL"),T))
        self.assertFalse(overlay.cancel(dict(side="BUY",fill=100),T))

    @patch("management.decide")
    def test_between_checks(self,decision):
        d=fixture()
        d["dxy"][-1]["value"]=100
        d["calendar"][0]["events"]=[dict(type="NFP",at=T+1860)]
        rows=[Candle(t,100,101,99,100,.1) for t in (T-60,T,T+60)]
        market=dict(asof_utc=T,flags=[],frames={"M1":{},"M5":{}},status="RESEARCH_ONLY")
        h=SimpleNamespace(rows={"M1":rows},at=lambda t:market)
        p=dict(idea(),kind="STOP",price=102,sl=98,tp=110,expires=T+300)
        decision.return_value=dict(plan=p,candidates=[p],blockers=[])
        r=phase(h,1,3,.1,Overlay(d))
        self.assertEqual(r["excluded"]["macro_cancel"],1)
        self.assertEqual(r["portfolio_usd"]["events"]["macro_cancel"],1)

    def test_missing_history(self):
        from management import study
        data,end=example(True)
        data["M1"]=data["M1"][-600:]
        empty=Overlay(dict(calendar=[],dxy=[],us10y=[]))
        r=compare(data,end,.1,empty)
        self.assertGreater(r["early"]["checks"],0)
        self.assertEqual(r["early"]["macro_missing_checks"],r["early"]["checks"])
        self.assertIn("later_macro_incomplete",study(data,end,.1,empty)["flags"])

    def test_comparison(self):
        data,end=example(True)
        data["M1"]=data["M1"][-600:]
        r=compare(data,end,.1,sample(end))
        self.assertIn("macro.FOMC_after",r["later"]["flags"])
        self.assertFalse(r["execution"])
