import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import bridge as b

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now=1800000003
        self.account=NS(login=321,server="Exness-Private",trade_mode=0,margin_mode=2,balance=456789)
        self.api=NS(account_info=lambda:self.account, terminal_info=lambda:NS(connected=True,data_path=tmp.name),
            ACCOUNT_TRADE_MODE_DEMO=0,ACCOUNT_MARGIN_MODE_RETAIL_HEDGING=2,TIMEFRAME_M5=5,
            symbol_info_tick=lambda _:NS(time=self.now,bid=100,ask=101),
            copy_rates_from_pos=lambda *args:[dict(time=self.now-3-i*300,open=99,high=101,low=97,close=100) for i in range(24,0,-1)])
        self.owner=b.pin(self.api)
        self.owner[2].mkdir(parents=True)
        self.wire=self.owner[2]/"XauNews.txt"
        self.header=f"{self.now};XAUUSD;0;1;2\n"
        self.wire.write_text(self.header+f"{self.now+2000};cpi;1;2;456789;;1\n")
    def run_vote(self,vote=lambda r,p:"BUY",elapsed=1):
        stamps=iter((self.now,self.now+elapsed))
        return b.cycle(self.api,self.owner,vote,lambda:next(stamps))
    def test_consensus_and_privacy(self):
        def check(role,payload):
            for forbidden in ("Private","456789","321","balance","login","server"):
                self.assertNotIn(forbidden,payload)
            return "SELL"
        self.assertEqual(self.run_vote(check),"V1;321;Exness-Private;BTCUSD;1800000000;1800000004;SELL;100")
    def test_disagree(self):
        self.assertRaises(ValueError,self.run_vote,lambda r,p:"BUY" if r==b.ROLES[0] else "SELL")
    def test_bad_response(self):
        for value in ("WAIT","BUY now","",None):
            self.assertRaises(ValueError,self.run_vote,lambda r,p:value)
    def test_timeout(self):
        self.assertRaises(ValueError,self.run_vote,elapsed=26)
    def test_switch(self):
        def switch(r,p):
            self.account.login=322
            return "BUY"
        self.assertRaises(ValueError,self.run_vote,switch)
    def test_real(self):
        self.account.trade_mode=2
        self.assertRaises(ValueError,self.run_vote)
    def test_windows(self):
        for delta in (-900,0,960):
            self.assertRaises(ValueError,b.calendar,self.header+f"{self.now+delta};cpi;;;;;1\n{self.now+2000};next;;;;;0",self.now)
    def test_missing_or_stale(self):
        for data in (self.header,self.header+"1;history;;;;;H",self.header+"bad"):
            self.assertRaises(ValueError,b.calendar,data,self.now)
        self.assertRaises(ValueError,b.calendar,self.wire.read_text(),self.now+46)
    def test_changed_news(self):
        def change(r,p):
            self.wire.write_text(self.header+f"{self.now+100};event;;;;;1")
            return "BUY"
        self.assertRaises(ValueError,self.run_vote,change)
    def test_gap(self):
        self.api.copy_rates_from_pos=lambda *a:[]
        self.assertRaises(ValueError,self.run_vote)

if __name__=="__main__":
    unittest.main()
