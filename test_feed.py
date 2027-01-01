import json
import tempfile
import unittest
from types import SimpleNamespace as Obj
from pathlib import Path
from unittest.mock import Mock
from contextlib import closing

import feed
import macro
import metrics
from learning import connect,save


class FeedTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"feed.json"
        self.t=1800000000
        self.delay=0
        self.api=Mock()
        self.api.terminal_info.return_value=Obj(connected=True,data_path=tmp.name)
        self.account=Obj(login=123,server="Exness-Trial",trade_mode=0,currency="USD")
        self.api.account_info.return_value=self.account
        self.api.symbol_info_tick.side_effect=lambda k:Obj(time=self.t-self.delay,bid=100 if k=="D" else 4)
        self.source=self.path.parent/"MQL5"/"Files"/"XauCalendar.json"
        self.source.parent.mkdir(parents=True)
        self.publish()

    def publish(self):
        self.source.write_text(json.dumps(dict(known=self.t,until=self.t+3000,
                               events=[dict(at=self.t+1200,type="USD_HIGH")])))

    def poll(self):
        return feed.collect(self.api,dict(dxy="D",us10y="U"),self.path,lambda:self.t)

    def test_history(self):
        self.assertIn("USD_HIGH_before",self.poll()["flags"])
        self.t+=3600
        self.publish()
        self.assertEqual(self.poll()["flags"],["USD_HIGH_before"])
        report=macro.load(self.path)
        self.assertIsNone(report.report(self.t-1)["quotes"]["dxy"]["current"])
        self.assertIn("calendar_coverage",report.report(self.t+1201)["flags"])
        self.api.order_send.assert_not_called()

    def test_atomic(self):
        self.poll()
        old=self.path.read_bytes()
        self.account.login=999
        with self.assertRaises(ValueError):
            self.poll()
        self.assertEqual(old,self.path.read_bytes())

    def test_missing(self):
        self.source.unlink()
        self.delay=901
        r=self.poll()
        self.assertIn("calendar_unavailable",r["flags"])
        self.assertEqual(r["missing_symbols"],["dxy","us10y"])

    def test_bad_symbol(self):
        with self.assertRaises(ValueError):
            feed.collect(self.api,dict(dxy="D",us10y="D"),self.path,lambda:self.t)
        self.assertFalse(self.path.exists())

    def test_regimes(self):
        state={}
        frame=dict(status="OK",regime="RANGE")
        result=dict(council=dict(briefs=dict(scalp=dict(frames=dict(M1=frame)))))
        ctx=dict(stream="a",stamp=60)
        metrics.observe(state,ctx,result)
        state["stream"]="a"
        frame["regime"]="SHOCK"
        metrics.observe(state,dict(ctx,stamp=120),result)
        self.assertEqual(state["last_change"]["changes"]["M1"],["RANGE","SHOCK"])
        metrics.observe(state,dict(ctx,stream="b"),result)
        self.assertNotIn("last_change",state)

    def test_reviews(self):
        with closing(connect(self.path)) as db,db:
            packet=dict(snapshot="one",initial=dict(bull=dict(vote="PASS")))
            save(db,"supervisor","XAUUSD",dict(events=[],review=packet))
            packet["challenges"]=dict(bull=dict(vote="VETO"))
            save(db,"supervisor","XAUUSD",dict(events=[],review=packet))
            counts,profiles=metrics.aggregate(db)
            self.assertEqual(counts["bull"]["PASS"],1)
            self.assertEqual(counts["bull"]["changed"],1)
            self.assertEqual(counts["bear"]["missing"],2)
            self.assertFalse(profiles)
