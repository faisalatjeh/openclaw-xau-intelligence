import unittest
from dataclasses import replace
from btc import Bar
from entry import plans, simulate, select, report
from test_market import series


class EntryTests(unittest.TestCase):
    def setUp(self):
        self.b=Bar(300,100,101,99,100,1)
        self.s=dict(side="BUY",profile="scalp",distance=10,reward_r=2,
                    max_spread=2,max_drift=3,hold_bars=6)

    def run_case(self,kind,*rows,slip=0,fee=0):
        p=plans(self.s,self.b,slip,fee)[kind]
        bars=[self.b]+[Bar(600+i*300,*r,1) for i,r in enumerate(rows)]
        return simulate(p,bars,0,len(bars))

    def test_market(self):
        self.assertEqual(self.run_case("MARKET",(100,125,99,115)),("TP",2,1))

    def test_sell_ask(self):
        self.s["side"]="SELL"
        self.assertEqual(self.run_case("MARKET",(100,109,78,88)),("SL",-1,1))

    def test_limit(self):
        self.assertEqual(self.run_case("LIMIT",(100,101,96,98),(98,120,98,119)),("TP",2,2))

    def test_stop(self):
        self.assertEqual(self.run_case("STOP",(100,104,99,103),(103,124,101,120)),("TP",2,2))

    def test_short_stop_limit(self):
        self.s["side"]="SELL"
        for kind in ("STOP","LIMIT"):
            self.assertEqual(self.run_case(kind,(100,104,96,99),(99,100,75,80))[0],"TP")

    def test_expiry(self):
        self.assertEqual(self.run_case("STOP",*[(100,101,99,100)]*2)[0],"EXPIRED")

    def test_invalidation(self):
        self.assertEqual(self.run_case("STOP",(100,100,90,91))[0],"CANCEL")

    def test_drift(self):
        self.assertEqual(self.run_case("MARKET",(104,105,100,103))[0],"CANCEL")

    def test_ambiguous(self):
        self.assertEqual(self.run_case("STOP",(100,130,90,115))[0],"SL")
        self.assertEqual(self.run_case("STOP",(100,130,96,115))[0],"INCOMPLETE")

    def test_costs(self):
        self.assertEqual(self.run_case("MARKET",(100,125,99,115),fee=6)[0],"RR_BLOCK")

    def test_choice(self):
        self.assertEqual(select({"MARKET":dict(fills=19,mean_r_per_case=2)}),"WAIT")
        self.assertEqual(select({"STOP":dict(fills=20,mean_r_per_case=.1)}),"STOP")

    def test_split(self):
        bars=series(length=2400)
        a=report(bars,0,0)
        changed=[replace(b,spread=500) if b.time>=a["holdout_from"] else b for b in bars]
        b=report(changed,0,0)
        self.assertTrue(a["training"]["profiles"])
        self.assertEqual(a["training"],b["training"])
        self.assertEqual(a["training_choices"],b["training_choices"])
        self.assertFalse(a["execution_allowed"])
