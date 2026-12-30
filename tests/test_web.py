import http.cookiejar
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
import socket
from pathlib import Path
from veeam_iso_builder import web
from veeam_iso_builder.web import Handler, Server

class WebTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.old=os.environ.get('XDG_CONFIG_HOME'); os.environ['XDG_CONFIG_HOME']=self.tmp.name
        self.server=Server(('127.0.0.1',0),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        self.url=f'http://127.0.0.1:{self.server.server_port}/'
        self.jar=http.cookiejar.CookieJar()
        self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.opener.open(self.url+'?token='+web.ACCESS).close()
    def post(self,**fields):
        with self.opener.open(self.url,urllib.parse.urlencode({'csrf':web.TOKEN,**fields}).encode()) as r: return r.read().decode()
    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(); self.tmp.cleanup()
        if self.old is None: os.environ.pop('XDG_CONFIG_HOME',None)
        else: os.environ['XDG_CONFIG_HOME']=self.old
    def test_local_ui_and_csrf(self):
        with self.opener.open(self.url) as r:
            body=r.read().decode(); self.assertIn('Source Media Manager',body); self.assertIn("frame-ancestors 'none'",r.headers['Content-Security-Policy'])
        data=urllib.parse.urlencode({'action':'remove','path':'/tmp/nowhere','csrf':'wrong'}).encode()
        with self.assertRaises(urllib.error.HTTPError) as err: self.opener.open(self.url,data)
        self.assertEqual(err.exception.code,403)
        data=urllib.parse.urlencode({'action':'remove','csrf':'비ASCII'}).encode()
        with self.assertRaises(urllib.error.HTTPError) as err: self.opener.open(self.url,data)
        self.assertEqual(err.exception.code,403)
    def test_other_local_users_need_the_token(self):
        good=urllib.parse.urlencode({'action':'remove','path':'/x','csrf':web.TOKEN}).encode()
        for url,data in ((self.url,None),(self.url+'?token=wrong',None),(self.url,good)):
            with self.assertRaises(urllib.error.HTTPError) as err: urllib.request.urlopen(url,data)
            self.assertEqual(err.exception.code,401); self.assertNotIn(web.TOKEN,err.exception.read().decode())
        c=next(iter(self.jar)); self.assertTrue(c.has_nonstandard_attr('HttpOnly')); self.assertEqual(c.get_nonstandard_attr('SameSite'),'Strict')
    def test_idle_connection_does_not_block_and_busy_is_reported(self):
        with socket.create_connection(('127.0.0.1',self.server.server_port)):
            with self.opener.open(self.url,timeout=5) as r: self.assertEqual(r.status,200)
        with web.BUSY, self.assertRaises(urllib.error.HTTPError) as err: self.post(action='remove',path='/x')
        self.assertEqual(err.exception.code,409)
    def test_password_confirmation_and_missing_field(self):
        body=self.post(action='vsa',hostname='x',output='/nonexistent/x.iso',admin='a',admin2='b',so='c',so2='c',accept='yes')
        self.assertIn('확인 값이 다릅니다',body)
        self.assertIn('필수 항목',self.post(action='add'))
    def test_damaged_catalog_is_reported(self):
        d=Path(self.tmp.name)/'veeam-iso-builder'; d.mkdir(exist_ok=True); (d/'catalog.json').write_text('[{}]')
        with self.opener.open(self.url) as r: self.assertIn('Invalid catalog',r.read().decode())
    def test_dns_rebinding_host_rejected(self):
        request=urllib.request.Request(self.url,headers={'Host':'attacker.example'})
        with self.assertRaises(urllib.error.HTTPError) as err: urllib.request.urlopen(request)
        self.assertEqual(err.exception.code,403)
