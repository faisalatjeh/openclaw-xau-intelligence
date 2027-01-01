import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from history import analyze,ar1,reaction,releases,terminal_ticks,ticks_file


class ArchiveTests(unittest.TestCase):
    def test_data(self):
        rows=releases()
        self.assertEqual(len(rows),36)
        self.assertEqual(rows[23]["first_k"],216)
        self.assertEqual(rows[33]["utc"],"2024-11-01T12:30:00Z")
        self.assertEqual(rows[34]["utc"],"2024-12-06T13:30:00Z")
        report=analyze(rows)
        self.assertEqual(report["walk_forward"]["ar1"]["n"],24)
        self.assertEqual(report["paired"]["published_preview"],dict(n=6,mae_k=74.833))
        self.assertEqual(report["paired"]["previous_three"]["n"],6)
        self.assertEqual(report["coverage"],{"NO_PRICE_SOURCE":36})
        self.assertNotIn("surprise_k",report["events"][0])

    def test_future(self):
        rows=releases()
        early=analyze(rows)["events"][12]
        rows[12]["first_k"]=-999
        later=analyze(rows)["events"][12]
        for key in ("ar1_k","previous_three_median_k"):
            self.assertEqual(early[key],later[key])
        self.assertEqual(ar1([120]*12),120)

    def test_price(self):
        r=reaction(100,[(99999,100,101),(100000,500,501),(160000,102,103),
                        (175000,108,109),(400002,100,101),(1015001,99,100)])
        self.assertEqual(r["moves"]["60"]["usd_oz"],2)
        self.assertEqual(r["moves"]["300"]["direction"],"NETRAL")
        self.assertNotIn("900",r["moves"])
        self.assertEqual(reaction(100,[(69999,10,11)])["status"],"NO_BASE")
        self.assertEqual(reaction(100,None)["status"],"MT5_ERROR")

    def test_tick_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"ticks.csv"
            p.write_text("symbol,time_msc,bid,ask\nXAUUSD,99990,100,101\nXAUUSD,160003,98,99\n")
            rows=[dict(at=100,first_k=150,preview=dict(forecast_k=100))]
            result=analyze(rows,ticks_file(p,"XAUUSD",rows))
            self.assertEqual(result["conditional_alignment_seconds"]["60"]["aligned"],1)
            self.assertEqual(result["conditional_alignment_seconds"]["900"]["n"],0)

    def test_api_read_only(self):
        api=Mock()
        api.copy_ticks_range.return_value=[dict(time_msc=99999,bid=100,ask=101)]
        self.assertEqual(terminal_ticks(api,"XAUUSD",100),[(99999,100,101)])
        self.assertEqual(len(api.mock_calls),1)
        self.assertEqual(api.copy_ticks_range.call_args.args[1].timestamp(),70)

    def test_previews_must_precede_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=Path(__file__).parent
            (root/"nfp.tsv").write_bytes((src/"nfp.tsv").read_bytes())
            (root/"previews.tsv").write_text((src/"previews.tsv").read_text().replace("2023-01-05","2023-01-06"))
            with self.assertRaises(ValueError):
                releases(root)
