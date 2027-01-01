import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from deploy import plan, register


class IntegrationTests(unittest.TestCase):
    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as d:
            env=dict(os.environ,HOME=d,USERPROFILE=d)
            cmd=[sys.executable,str(Path(__file__).with_name("btc.py")),"--suite","--sample"]
            result=json.loads(subprocess.check_output(cmd,env=env))
            self.assertTrue({"council","audit","management","memory","entry","comparison","market"}<=result.keys())
            self.assertFalse(result["suite"]["execution_allowed"])
            self.assertEqual(result["suite"]["paper_side"],"WAIT")
            path=Path(result["suite"]["dashboard"])
            self.assertEqual(path.parent.parent.resolve(),Path(d).resolve())
            doc=path.read_text(encoding="utf-8")
            self.assertIn(result["memory"]["id"],doc)
            self.assertIn("stress",doc)
            self.assertNotIn("<script",doc)
            self.assertIn("SYNTHETIC",doc)
            for extra in (["--bars","1900"],["--watch"]):
                failed=subprocess.run(cmd+extra,env=env,capture_output=True)
                self.assertNotEqual(failed.returncode,0)
                self.assertEqual(doc,path.read_text(encoding="utf-8"))

    def test_preview(self):
        cmd=[sys.executable,str(Path(__file__).with_name("deploy.py")),"--agent","main"]
        self.assertTrue(json.loads(subprocess.check_output(cmd))["preview"])

    def test_inputs(self):
        for sym,agent in (("XAUUSD","main"),("BTCUSD","bad agent"),("BTCUSD;","main")):
            with self.assertRaises(ValueError):
                plan(sym,agent,2400,1,0,False)

    @patch("deploy.subprocess.run")
    @patch("deploy.subprocess.check_output")
    def test_job(self,read,run):
        args=plan("BTCUSDm","main",2400,1,0,True)
        self.assertIn("--no-deliver",args)
        self.assertIn("--reviews",args[-1])
        read.return_value='{"jobs":[]}'
        register("openclaw",args)
        run.assert_called_once_with(["openclaw",*args],check=True)

    @patch("deploy.subprocess.run")
    @patch("deploy.subprocess.check_output")
    def test_duplicate_and_incomplete(self,read,run):
        args=plan("BTCUSD","main",2400,1,0,False)
        for data in (dict(jobs=[dict(name=args[3].upper())]),dict(jobs=[],total=2),dict(jobs=[],hasMore=True)):
            read.return_value=json.dumps(data)
            with self.assertRaises(ValueError):
                register("openclaw",args)
        run.assert_not_called()
