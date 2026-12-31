import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from xau import Candle
from intelligence import example
from management import MODES, reserve, step, phase, study, stats, cancelled


def idea(profile="scalp"):
    return dict(profile=profile,kind="MARKET",side="BUY",price=100,sl=98,tp=104,
                hold_seconds=1800,spread=.1,expires=360,blockers=[],points=4,net_rr=1.8)


def filled():
    return dict(idea(),fill=100,risk=2,until=2100,budget=25)


class ExitTests(unittest.TestCase):
    def setUp(self):
        self.p=filled()
        self.prev=Candle(240,101,103,100,103,.1)
        self.b=Candle(300,103,103.5,102,103,.1)
        self.f=dict(status="OK",event="BOS_UP",pivot_low=101.6,pivot_high=106)

    def run_step(self,mode,**changes):
        return step(self.p,mode,replace(self.b,**changes),self.prev,self.f,.1)

    def test_fixed(self):
        self.assertIsNone(self.run_step("fixed"))
        self.assertEqual(self.p,filled())

    def test_break_even(self):
        label,r=self.run_step("breakeven",l=99)
        self.assertEqual(label,"BREAKEVEN")
        self.assertAlmostEqual(r,0)

    def test_lock(self):
        label,r=self.run_step("lock",l=100)
        self.assertEqual(label,"LOCK")
        self.assertAlmostEqual(r,.5)

    def test_partial(self):
        self.run_step("partial")
        self.assertEqual(self.p["remaining"],.5)
        _,r=step(self.p,"partial",Candle(360,102,105,101,104,.1),self.b,None,.1)
        self.assertAlmostEqual(r,(2.9+3.9)/4)

    def test_structure_tightens_only(self):
        self.run_step("structure")
        self.assertAlmostEqual(self.p["sl"],101.5)
        self.f["pivot_low"]=96
        self.run_step("structure")
        self.assertAlmostEqual(self.p["sl"],101.5)

    def test_one_extension(self):
        self.run_step("target",h=104.5)
        self.assertEqual(self.p["tp"],105)
        self.assertEqual(self.run_step("target",h=105)[0],"TP")

    def test_reversal(self):
        self.f["event"]="CHOCH_DOWN"
        why,r=self.run_step("reversal",l=90)
        self.assertEqual(why,"REVERSAL")
        self.assertAlmostEqual(r,1.45)

    def test_gap_priority(self):
        self.f["event"]="BOS_DOWN"
        why,r=self.run_step("combined",o=96,l=95)
        self.assertEqual(why,"GAP_SL")
        self.assertAlmostEqual(r,-2.05)

    def test_no_lookahead(self):
        self.prev=replace(self.prev,c=100)
        self.assertIsNone(self.run_step("combined",h=103.9,l=99))
        self.assertEqual(self.p,filled())

    def test_short(self):
        self.p.update(side="SELL",sl=102,tp=96)
        self.prev=replace(self.prev,c=97,l=97)
        self.f["event"]="BOS_DOWN"
        why,r=self.run_step("lock",o=97,h=100,l=97,c=98)
        self.assertEqual(why,"LOCK")
        self.assertAlmostEqual(r,.5)

    def test_combined(self):
        why,r=self.run_step("combined",h=104.2,l=101)
        self.assertEqual(why,"STRUCTURE")
        self.assertTrue(self.p["extended"])
        self.assertAlmostEqual(r,(2.9+1.4)/4)

    def test_pending(self):
        self.assertTrue(cancelled(idea(),None,360))
        self.assertTrue(cancelled(idea(),dict(blockers=["shock"],candidates=[]),300))
        self.assertFalse(cancelled(filled(),None,400))


class PortfolioTests(unittest.TestCase):
    def test_capacity(self):
        book={"scalp":filled()}
        b=Candle(240,100,103,99,102,.1)
        def allocate():
            return reserve(book,idea("swing"),b,"TREND_UP",.1)
        self.assertIsNotNone(allocate())
        self.assertIsNone(reserve(book,idea(),b,"TREND_UP",.1))
        self.assertIsNone(reserve(book,idea("swing"),b,"RANGE",.1))
        book["scalp"]["side"]="SELL"
        self.assertIsNone(allocate())
        book["scalp"].update(side="BUY",budget=51)
        self.assertIsNone(allocate())
        book["scalp"]=dict(idea(),budget=25)
        self.assertIsNone(allocate())

    def test_risk_at_worst_fill(self):
        p=reserve({},idea(),None,"RANGE",.1)
        self.assertLessEqual(p["ounces"]*(2*1.2+.1),25)

    def test_drawdown(self):
        self.assertEqual(stats([-1,2,-1,-2])["closed_dd"],3)

    @patch("management.decide")
    def test_paired_entries(self,decision):
        plan=idea()
        decision.return_value=dict(plan=plan,candidates=[plan],blockers=[])
        rows=[Candle(240,100,101,99,100,.1),Candle(300,99.9,101,99,100,.1),
              Candle(360,100,105,99,104,.1)]
        h=SimpleNamespace(rows={"M1":rows},at=lambda t:dict(frames={"M5":{},"M1":{}}))
        done=phase(h,1,3,.1)
        self.assertEqual(done["matched"],1)
        for key in MODES:
            self.assertAlmostEqual(done["exits_r"][key]["net"],1.95)
        self.assertEqual(phase(h,1,2,.1)["excluded"]["end"],1)
        rows[-1]=replace(rows[-1],ts=420)
        gap=phase(h,1,3,.1)
        self.assertEqual(gap["excluded"]["gap"],1)
        self.assertTrue(gap["portfolio_usd"]["incomplete"])

    @patch("management.decide")
    def test_three_profiles(self,decision):
        rows=[Candle(t,99.9,100.3,99.8,100,.1) for t in range(240,960,60)]
        for i,b in enumerate(rows):
            price=100+min(2,max(0,(b.ts-240)//300))*1.3
            rows[i]=replace(b,o=price-.1,h=price+.2,l=price-.2,c=price)
        plans=[]
        for i,profile in enumerate(("scalp","intraday","swing")):
            price=100+i*1.3
            p=dict(idea(profile),price=price,sl=price-2,tp=price+4,expires=360+i*300)
            plans.append(dict(plan=p,candidates=[p],blockers=[]))
        decision.side_effect=plans
        market=dict(frames={"M5":dict(regime="TREND_UP"),"M1":{},"M15":{}})
        h=SimpleNamespace(rows={"M1":rows},at=lambda t:market)
        stats=phase(h,1,len(rows),.1)["portfolio_usd"]
        self.assertEqual(stats["peak_slots"],3)
        self.assertEqual(stats["peak_reserved"],75)
        self.assertEqual(stats["events"]["add_plan"],2)

    @patch("management.decide")
    def test_fading_add(self,decision):
        rows=[Candle(t,99.9,100.3,99.8,100,.1) for t in range(240,720,60)]
        rows[5]=replace(rows[5],h=102,c=102)
        base=idea()
        extra=dict(idea("intraday"),price=103,sl=101,tp=107,expires=1200,kind="STOP")
        rows[6]=replace(rows[6],o=102,h=102.2,l=101.01,c=101.01)
        decision.side_effect=[dict(plan=p,candidates=[p],blockers=[]) for p in (base,extra)]
        market=dict(frames={"M5":dict(regime="TREND_UP"),"M1":{}})
        h=SimpleNamespace(rows={"M1":rows},at=lambda t:market)
        events=phase(h,1,len(rows),.1)["portfolio_usd"]["events"]
        self.assertEqual(events["cancel_or_expire"],1)

    def test_no_execution(self):
        data,end=example(True)
        data["M1"]=data["M1"][-600:]
        result=study(data,end,.1)
        self.assertFalse(result["execution"])
        self.assertEqual(result["status"],"HOLD")
        for part in ("early","later"):
            self.assertEqual(set(result[part]["exits_r"]),set(MODES))
