import os
import subprocess
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class CLITests(unittest.TestCase):
    def test_run_sh_gui_and_cli(self):
        with tempfile.TemporaryDirectory() as d:
            env=os.environ.copy(); env['XDG_CONFIG_HOME']=d+'/config'; env['XDG_DATA_HOME']=d+'/data'
            self.assertEqual(subprocess.run(['./run.sh','--help'], cwd=ROOT, env=env, stdout=subprocess.DEVNULL).returncode,0)
            proc=subprocess.Popen(['./run.sh'], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                line=proc.stdout.readline(); self.assertIn('127.0.0.1:8765',line)
                with urllib.request.urlopen('http://127.0.0.1:8765/',timeout=5) as r: self.assertEqual(r.status,200)
            finally:
                proc.terminate(); proc.communicate(timeout=5)
