import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from types import SimpleNamespace
import council
import reviewers
import install
from test_council import packet,responses


class BridgeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"journal.sqlite3"
        self.ctx=dict(stamp=600,stream="A")
        self.source="MT5_XAUUSD"
        self.report=packet()
        self.result=dict(flags=["initial_incomplete","challenge_incomplete"],status="HOLD",
                         council=council.review(self.report,self.source,now=601))
        clock=patch("reviewers.time.time",return_value=601)
        self.clock=clock.start()
        self.addCleanup(clock.stop)
        self.refresh=Mock(side_effect=self.check)

    def check(self,ctx,a,b):
        ctx.update(self.ctx)
        return dict(council=council.review(self.report,self.source,a,b,now=602))

    def answer(self,agent,prompt,deadline):
        obj=json.JSONDecoder().raw_decode(prompt.split("fixed fields ")[1])[0]
        return dict(obj,vote="PASS",evidence="Test only")

    def poll(self,stop=False):
        return reviewers.run(self.path,"paper",self.ctx,self.result,self.refresh,lambda:stop)

    def test_rounds_and_limit(self):
        with patch("reviewers.invoke",side_effect=self.answer) as api:
            self.assertEqual(self.poll()["council"]["chief"]["status"],"PAPER_REVIEW_ONLY")
            self.assertIs(self.poll(),self.result)
            self.assertEqual(api.call_count,16)

    def test_stop(self):
        with patch("reviewers.invoke",side_effect=self.answer) as api:
            self.assertEqual(self.poll(True)["status"],"HOLD")
            self.assertEqual(api.call_count,8)
            self.refresh.assert_not_called()

    def test_veto(self):
        with patch("reviewers.invoke",side_effect=lambda *a:dict(self.answer(*a),vote="VETO")):
            self.assertIn("first_round_blocked",self.poll()["flags"])
            self.refresh.assert_not_called()

    def test_change(self):
        self.report["sessions"]={"changed":True}
        with patch("reviewers.invoke",side_effect=self.answer):
            self.assertEqual(self.poll()["status"],"HOLD")

    def test_late(self):
        self.clock.return_value=659
        with patch("reviewers.invoke") as api:
            self.assertIs(self.poll(),self.result)
            api.assert_not_called()

    def test_bad_output(self):
        with patch("reviewers.invoke",return_value={}):
            self.assertEqual(self.poll()["status"],"HOLD")
            self.refresh.assert_not_called()

    def test_command(self):
        row=responses("x")[0]
        out=dict(status="ok",result=dict(payloads=[dict(text=json.dumps(row))]))
        with patch("reviewers.shutil.which",return_value="openclaw.cmd"),patch(
                "reviewers.subprocess.run",return_value=SimpleNamespace(stdout=json.dumps(out))) as cmd:
            self.assertEqual(reviewers.invoke("paper","data & test",620),row)
            self.assertEqual(cmd.call_args.kwargs["input"],b"data & test")
            self.assertNotIn("--deliver",cmd.call_args.args[0])
            with self.assertRaises(ValueError):
                reviewers.invoke("a & b","",620)

    def test_install_layout(self):
        target=self.path.parent/"skill"
        install.stage(target)
        for f in ("SKILL.md","orchestrator.py","reviewers.py","forward.py"):
            self.assertTrue((target/f).is_file())
        with self.assertRaises(FileExistsError):
            install.stage(target)
