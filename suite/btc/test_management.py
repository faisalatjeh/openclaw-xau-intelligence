import unittest
from dataclasses import replace
from btc import Bar, fixture
from management import simulate, report, MODES


class ManagementTests(unittest.TestCase):
    def run_exit(self, mode, rows, d=1, fee=0, slip=0):
        # Mirror prices for shorts and subtract the unit spread to form bid bars.
        def bar(i,o,h,l,c):
            if d<0:
                o,h,l,c=[199-x for x in (o,l,h,c)]
            return Bar(300*(i+1),o,h,l,c,1)
        bars=[bar(i,100,101,99,100) for i in range(14)]
        bars.extend(bar(i+14,*row) for i,row in enumerate(rows))
        p=dict(price=100,direction=d,sl=100-10*d,tp=100+20*d,expires=99999)
        return simulate(bars,14,len(bars),p,95 if d>0 else 104,mode,slip,fee)

    def test_break_even_after_costs(self):
        for d in (1,-1):
            r=self.run_exit("breakeven",[(100,110,93,109),(109,110,95,97)],d,1,1)
            self.assertEqual(r["reason"],"BREAKEVEN")
            self.assertEqual(r["net_r"],0)

    def test_gap_beyond_stop(self):
        r=self.run_exit("breakeven",[(100,110,93,109),(84,90,80,85)])
        self.assertAlmostEqual(r["net_r"],-1.6)

    def test_lock(self):
        for d in (1,-1):
            r=self.run_exit("lock",[(100,114,99,113),(113,115,100,105)],d)
            self.assertAlmostEqual(r["net_r"],.4)

    def test_trailing_does_not_loosen(self):
        r=self.run_exit("trailing",[(100,116,99,115),(115,116,111,112),(112,113,106,107)])
        self.assertEqual(r["reason"],"TRAIL")
        self.assertAlmostEqual(r["net_r"],1)

    def test_partial_once_and_costs(self):
        for d in (1,-1):
            r=self.run_exit("partial",[(100,112,96,111),(112,116,111,115),(114,121,113,120)],d,1,1)
            self.assertTrue(r["partial"])
            self.assertAlmostEqual(r["net_r"],1.4)

    def test_invalidation_next_open(self):
        r=self.run_exit("early",[(100,101,91,100),(100,101,92,94),(96,100,95,98)])
        self.assertEqual(r["reason"],"INVALIDATED")
        self.assertAlmostEqual(r["net_r"],-.4)

    def test_reversal(self):
        r=self.run_exit("early",[(100,101,97,98),(97,99,92,93)])
        self.assertEqual(r["reason"],"REVERSAL")

    def test_stop_priority(self):
        for mode in MODES:
            r=self.run_exit(mode,[(100,123,89,115)])
            self.assertEqual(r["net_r"],-1)

    def test_same_cases(self):
        r=report(fixture(),1,0)
        for group in ("training","holdout"):
            self.assertGreater(r[group]["cases"],0)
            for m in MODES:
                self.assertEqual(sum(r[group]["metrics"][m]["exits"].values()),r[group]["cases"])
        self.assertFalse(r["execution_allowed"])

    def test_split(self):
        bars=fixture(1200)
        a=report(bars,1,0)
        b=report([replace(x,spread=0) if x.time>=a["holdout_from"] else x for x in bars],1,0)
        self.assertEqual(a["training"],b["training"])
        self.assertEqual(a["training_leader"],b["training_leader"])
        self.assertEqual(b["review"],"WAIT")
