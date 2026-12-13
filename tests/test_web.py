import os
import re
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import HTTPServer
from pathlib import Path
from veeam_iso_builder.web import Handler

class WebTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.old=os.environ.get('XDG_CONFIG_HOME'); os.environ['XDG_CONFIG_HOME']=self.tmp.name
        self.server=HTTPServer(('127.0.0.1',0),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        self.url=f'http://127.0.0.1:{self.server.server_port}/'
    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(); self.tmp.cleanup()
        if self.old is None: os.environ.pop('XDG_CONFIG_HOME',None)
        else: os.environ['XDG_CONFIG_HOME']=self.old
    def test_local_ui_and_csrf(self):
        with urllib.request.urlopen(self.url) as r:
            body=r.read().decode(); self.assertIn('Source Media Manager',body); self.assertIn("frame-ancestors 'none'",r.headers['Content-Security-Policy'])
        data=urllib.parse.urlencode({'action':'remove','path':'/tmp/nowhere','csrf':'wrong'}).encode()
        with self.assertRaises(urllib.error.HTTPError) as err: urllib.request.urlopen(self.url,data)
        self.assertEqual(err.exception.code,403)
    def test_dns_rebinding_host_rejected(self):
        request=urllib.request.Request(self.url,headers={'Host':'attacker.example'})
        with self.assertRaises(urllib.error.HTTPError) as err: urllib.request.urlopen(request)
        self.assertEqual(err.exception.code,403)
