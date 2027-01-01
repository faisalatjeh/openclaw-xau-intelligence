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

    def test_local(self):
        row=responses("x")[0]
        with patch("reviewers.HTTPConnection") as client:
            conn=client.return_value
            resp=conn.getresponse.return_value
            resp.status=200
            resp.read.return_value=json.dumps(dict(done=True,response=json.dumps(row)))
            self.assertEqual(reviewers.invoke("local:1b","data & test",620),row)
            client.assert_called_once_with("127.0.0.1",11434,timeout=19)
            self.assertEqual(conn.request.call_args.args[:2],("POST","/api/generate"))
            resp.status=302
            with self.assertRaises(RuntimeError):
                reviewers.invoke("local","",620)
            for model in ("x-cloud","remote:cloud","https://example.com"):
                with self.assertRaises(ValueError):
                    reviewers.invoke(model,"",620)

    def test_install_layout(self):
        target=self.path.parent/"skill"
        install.stage(target)
        for f in ("SKILL.md","orchestrator.py","reviewers.py","forward.py","XauCalendar.mq5"):
            self.assertTrue((target/f).is_file())
        with self.assertRaises(FileExistsError):
            install.stage(target)
