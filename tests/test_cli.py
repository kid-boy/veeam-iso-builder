import json
import os
import subprocess
import tempfile
import unittest
import urllib.error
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
                url=line.split()[2]
                with self.assertRaises(urllib.error.HTTPError) as err: urllib.request.urlopen('http://127.0.0.1:8765/',timeout=5)
                self.assertEqual(err.exception.code,401)
                opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
                with opener.open(url,timeout=5) as r: self.assertEqual(r.status,200); self.assertEqual(r.url,'http://127.0.0.1:8765/')
            finally:
                proc.terminate(); proc.communicate(timeout=5)
    def cli(self,home,*args):
        env={**os.environ,'XDG_CONFIG_HOME':home+'/config','XDG_DATA_HOME':home+'/data'}
        return subprocess.run(['./run.sh',*args],cwd=ROOT,env=env,capture_output=True,text=True,stdin=subprocess.DEVNULL)
    def test_version_history_and_partial_scan(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn('0.3.0',self.cli(d,'--version').stdout)
            self.assertEqual(json.loads(self.cli(d,'history').stdout),[])
            (Path(d)/'broken.iso').write_text('not an iso')
            r=self.cli(d,'media','scan',d)
            self.assertEqual(r.returncode,2); self.assertEqual(json.loads(r.stdout),[]); self.assertIn('broken.iso',r.stderr)
            self.assertEqual(self.cli(d,'media','remove','/nowhere.iso').returncode,1)
            template=Path(d)/'bad.xml'; template.write_text('<broken')
            r=self.cli(d,'windows','--vbr-template',str(template),'--output',d+'/w.iso','--accept-veeam','--accept-windows')
            self.assertEqual(r.returncode,1); self.assertNotIn('Traceback',r.stderr)
            self.assertEqual(json.loads(self.cli(d,'history').stdout)[-1]['status'],'failed: ProfileValidationError')
