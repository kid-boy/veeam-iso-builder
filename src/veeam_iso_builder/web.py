"""Local-only web frontend; all operations use the same engine as the CLI."""
from __future__ import annotations
import html
import secrets
import threading
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from . import __version__, build
from .media import Catalog
from .state import config_dir, load_settings, save_settings

TOKEN=secrets.token_urlsafe(32)  # CSRF, only visible inside an authenticated page
ACCESS=secrets.token_urlsafe(32)  # printed on the terminal; loopback is shared by all local users
SESSION=secrets.token_urlsafe(32)  # cookie value issued in exchange for ACCESS
BUSY=threading.Lock()  # one operation at a time; pages stay readable meanwhile
STYLE='body{font:15px system-ui,sans-serif;max-width:1100px;margin:2em auto;padding:0 1em;color:#172229}h1,h2{color:#126256}nav{display:flex;gap:1em;flex-wrap:wrap}form{display:inline-grid;vertical-align:top;gap:.5em;border:1px solid #cddbd8;border-radius:8px;padding:1em;margin:.4em;max-width:28em;width:90%}label{display:grid;gap:.2em}label.check{display:flex}input{box-sizing:border-box;padding:.5em;width:100%}input[type=checkbox]{width:auto}button{padding:.6em;background:#126256;color:white;border:0;border-radius:4px}.warn{background:#fff1cb;padding:1em}.notice{background:#dcefeb;padding:1em}.scroll{overflow:auto}td,th{border:1px solid #ddd;padding:.4em;vertical-align:top}pre{white-space:pre-wrap;overflow-wrap:anywhere}'

def same(a,b): return secrets.compare_digest(a.encode('utf-8','replace'),b.encode())

def esc(v): return html.escape(str(v), quote=True)
def input_(name, label, typ='text', value='', required=False):
    extra=(' required' if required else '')+(' autocomplete="new-password"' if typ=='password' else '')
    return f'<label>{esc(label)}<input name="{esc(name)}" type="{typ}" value="{esc(value)}"{extra}></label>'
def check(name, label): return f'<label class="check"><input type="checkbox" name="{name}" value="yes"> {esc(label)}</label>'
def form(action, inner, title):
    return f'<form method="post"><h3>{esc(title)}</h3><input type="hidden" name="csrf" value="{TOKEN}"><input type="hidden" name="action" value="{action}">{inner}<button>실행</button></form>'

def page(message=''):
    settings=load_settings()
    try: entries=Catalog().entries
    except (OSError,ValueError) as e: entries=[]; message=(message+' · ' if message else '')+'ISO 목록을 읽지 못했습니다: '+str(e)
    table=''.join('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in (e['filename'],e['type'],e['size'],e['label'],e['bios'],e['uefi'],e['sha256'],e['path'],e.get('duplicate_of') or ''))+'</tr>' for e in entries)
    network=(input_('static_ip','고정 IP/프리픽스 (DHCP면 비움)')+input_('mac','대상 NIC MAC 주소 (고정 IP 필수)')+input_('gateway','게이트웨이')+input_('dns','DNS 주소 (쉼표 구분)'))
    zone=input_('timezone','시간대',value='Asia/Seoul',required=True)
    body=f'<h1>Veeam ISO Builder <small>{esc(__version__)}</small></h1><p>비공식 커뮤니티 프로젝트 · Veeam과 제휴하지 않습니다.</p>'
    body+='<p class="warn">주의: VSA/VIA 자동 설치는 대상 디스크를 지울 수 있습니다. 초기 설정 후 설치 ISO와 cidata를 분리하세요. 생성 ISO의 비밀번호 해시를 안전하게 보관하세요.</p>'
    if message: body+=f'<p class="notice">{esc(message)}</p>'
    body+='<nav><a href="#media">미디어</a> <a href="#appliance">VSA/VIA</a> <a href="#windows">Windows</a> <a href="#ubuntu">Ubuntu</a> <a href="#settings">설정</a> <a href="#history">기록</a></nav>'
    body+='<h2 id="media">Source Media Manager</h2><p>Linux 서버의 절대 경로를 입력하세요. USB, SMB/NFS는 먼저 운영체제에서 마운트해야 합니다. 이름과 종류는 추정값입니다.</p>'
    body+=form('add',input_('path','ISO 파일 경로',required=True)+input_('sha256','제품사 공식 SHA-256 (선택, 다르면 등록 안 함)'),'ISO 등록')+form('scan',input_('path','폴더 경로',required=True),'하위 폴더 검색')
    body+=form('remove',input_('path','등록 삭제할 ISO 경로',required=True),'목록에서 삭제 (원본 유지)')+form('verify',input_('path','검증할 등록 ISO 경로',required=True)+input_('sha256','제품사 공식 SHA-256 (선택)'),'SHA-256 재검사')
    body+=form('import',input_('path','가져올 JSON/CSV 경로',required=True),'목록 가져오기')+form('export',input_('path','저장할 JSON/CSV 경로',required=True),'목록 내보내기')
    body+='<div class="scroll"><table><thead><tr><th>파일</th><th>종류</th><th>바이트</th><th>레이블</th><th>BIOS</th><th>UEFI</th><th>SHA-256</th><th>경로</th><th>중복</th></tr></thead><tbody>'+table+'</tbody></table></div>'
    body+='<h2 id="appliance">VSA / VIA Seed ISO</h2><p>Veeam 13.2 공식 방식 · UEFI와 별도 CD/DVD 2개 · MFA는 최초 로그인에서 등록합니다. NTP 서버는 설치 대상이 접근할 수 있어야 하며, 실제 Appliance에서는 아직 검증하지 않았습니다.</p>'
    for kind in ('VSA','VIA'):
        extra=check('single','VIA 단일 디스크')+check('lhr','VIA Hardened Repository 역할') if kind=='VIA' else ''
        inner=input_('hostname','호스트 이름',required=True)+input_('output','결과 ISO 경로',value=str(Path(settings['output'])/(kind.lower()+'-seed.iso')),required=True)+input_('admin','veeamadmin 비밀번호','password',required=True)+input_('admin2','veeamadmin 비밀번호 확인','password',required=True)+input_('so','veeamso 비밀번호','password',required=True)+input_('so2','veeamso 비밀번호 확인','password',required=True)+zone+input_('ntp','NTP 서버 (선택, 쉼표 구분)')+network+extra+check('accept','Veeam 및 타사 라이선스 동의')
        body+=form(kind.lower(),inner,kind+' 생성')
    body+='<h2 id="windows">Windows VBR 응답 미디어</h2><p>Veeam 원본 ISO 또는 여기서 추출한 VbrAnswerFile_install.xml 경로를 입력합니다. 기본 Windows 응답 파일은 부분 설정으로, Windows 설치와 관리자 로그인은 수동입니다. 별도 답변 파일을 제공할 수 있습니다.</p>'
    body+=form('windows',input_('source','Veeam 13 원본 ISO 또는 XML 템플릿',required=True)+input_('windows_answer','기존 Windows Autounattend.xml (선택)')+input_('output','결과 ISO 경로',value=str(Path(settings['output'])/'windows-answer.iso'),required=True)+check('accept_veeam','Veeam 라이선스 동의')+check('accept_windows','Microsoft 라이선스 동의')+check('first_logon','최초 관리자 로그인 시 VBR 설치 시도 (UAC 확인 가능)'),'Windows 응답 ISO 생성')
    body+='<h2 id="ubuntu">Ubuntu Server Custom OS</h2><p>Ubuntu 원본 ISO의 부팅 정보를 재사용합니다. 자동 설치 확인을 건너뛰려면 부팅 커널에 autoinstall을 추가해야 합니다. 실제 VM 부팅은 별도 검증이 필요합니다.</p>'
    body+=form('ubuntu',input_('source','Ubuntu Server ISO 경로',required=True)+input_('output','결과 ISO 경로',value=str(Path(settings['custom_os'])/'ubuntu-custom.iso'),required=True)+input_('hostname','호스트 이름',required=True)+input_('username','사용자 이름',required=True)+input_('password','사용자 비밀번호','password',required=True)+input_('password2','사용자 비밀번호 확인','password',required=True)+input_('packages','설치 패키지 (쉼표 구분)')+input_('ssh_key','SSH 공개키 내용 (선택, 입력하면 SSH 비밀번호 로그인 차단)')+zone+network,'Ubuntu ISO 생성')
    body+='<h2 id="settings">경로 설정</h2>'+form('settings',''.join(input_(k,k,value=v,required=True) for k,v in settings.items()),'저장')
    history=config_dir()/'history.jsonl'
    body+='<h2 id="history">빌드 기록</h2><pre>'+esc(history.read_text(encoding='utf-8')[-12000:] if history.exists() else '아직 기록이 없습니다.')+'</pre>'
    return '<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Veeam ISO Builder</title><style>'+STYLE+'</style><body>'+body+'</body></html>'

def split(value): return [x.strip() for x in value.split(',') if x.strip()]

def confirmed(v,name):
    # A typing error here would lock the user out of the installed system.
    if v[name]!=v[name+'2']: raise ValueError('비밀번호와 확인 값이 다릅니다.')
    return v[name]

def bulk_result(label,c,added):
    text=f'{label}: {len(added)}건'
    if c.failures: text+=f", 건너뜀: {len(c.failures)}건 ("+'; '.join(f"{f['path']}: {f['error']}" for f in c.failures[:10])+(' …' if len(c.failures)>10 else '')+')'
    return text

def operate(v):
    action=v.get('action',''); out=v.get('output','')
    if action in ('add','scan','remove','verify','import','export'): c=Catalog()
    if action=='add': c.add(v['path'],'file',v.get('sha256','')); return '등록: 1건'
    if action=='scan': return bulk_result('등록',c,c.add_source('directory',v['path']))
    if action=='remove': c.remove(v['path']); return '목록에서 삭제했습니다. 원본은 그대로입니다.'
    if action=='verify': return 'SHA-256 일치' if c.verify(v['path'],v.get('sha256','')) else 'SHA-256 불일치 또는 원본이 없습니다.'
    if action=='import': return bulk_result('가져옴',c,c.import_file(Path(v['path'])))
    if action=='export': c.export(Path(v['path'])); return '목록을 저장했습니다.'
    if action=='settings': save_settings({k:v[k] for k in load_settings()}); return '경로를 저장했습니다.'
    dns=split(v.get('dns','')); zone=v.get('timezone') or 'Asia/Seoul'
    if action in ('vsa','via'):
        cfg={'hostname':v['hostname'],'veeamadmin_password':confirmed(v,'admin'),'veeamso_password':confirmed(v,'so'),'timezone':zone,'ntp_servers':split(v.get('ntp','')),'accept_licenses':v.get('accept')=='yes','static_ip':v.get('static_ip',''),'first_nic_mac':v.get('mac',''),'gateway':v.get('gateway',''),'dns_servers':dns,'via_single_disk':v.get('single')=='yes','via_role':'veeam-lhr' if v.get('lhr')=='yes' else 'vbproxy'}
        return '생성: '+str(build.appliance(Path(out),action,cfg))
    if action=='windows':
        src=Path(v['source']); return '생성: '+str(build.windows(Path(out),src if src.suffix.lower()=='.iso' else None,src if src.suffix.lower()!='.iso' else None,Path(v['windows_answer']) if v.get('windows_answer') else None,accept_veeam=v.get('accept_veeam')=='yes',accept_windows=v.get('accept_windows')=='yes',first_logon=v.get('first_logon')=='yes'))
    if action=='ubuntu':
        cfg={'hostname':v['hostname'],'username':v['username'],'password':confirmed(v,'password'),'timezone':zone,'ssh_keys':[v.get('ssh_key','')],'packages':split(v.get('packages','')),'static_ip':v.get('static_ip',''),'mac':v.get('mac',''),'gateway':v.get('gateway',''),'dns':dns}
        return '생성: '+str(build.ubuntu(Path(v['source']),Path(out),cfg))
    raise ValueError('Unknown operation')

class Handler(BaseHTTPRequestHandler):
    timeout=30  # drop idle or deliberately slow connections
    server_version='veeam-iso-builder'; sys_version=''
    def log_message(self, *args): pass  # No secrets or query strings in logs.
    def valid_host(self):
        return self.headers.get('Host','') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
    def cookie_name(self): return f'veeam_iso_builder_{self.server.server_port}'
    def authenticated(self):
        try: item=SimpleCookie(self.headers.get('Cookie','')).get(self.cookie_name())
        except CookieError: return False
        return item is not None and same(item.value,SESSION)
    def send_html(self, text, status=200, headers=()):
        data=text.encode('utf-8','replace'); self.send_response(status)
        for name,value in (('Content-Type','text/html; charset=utf-8'),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','same-origin'),('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"),('Content-Length',str(len(data))),*headers): self.send_header(name,value)
        self.end_headers(); self.wfile.write(data)
    def send_page(self, message='', status=200): self.send_html(page(message),status)
    def send_login(self):
        self.send_html(f'<!doctype html><html lang="ko"><meta charset="utf-8"><title>Veeam ISO Builder</title><style>{STYLE}</style><body><h1>Veeam ISO Builder</h1><p>프로그램을 실행한 터미널에 표시된 주소로 접속하거나 접속 토큰을 입력하세요.</p><form method="get" action="/"><label>접속 토큰<input name="token" type="password" autocomplete="off" required></label><button>접속</button></form></body></html>',401)
    def do_GET(self):
        url=urlsplit(self.path)
        if not self.valid_host() or url.path!='/': self.send_error(403); return
        token=parse_qs(url.query).get('token',[''])[-1]
        if token and same(token,ACCESS):
            # Redirect so the token does not stay in the address bar.
            self.send_html('',303,(('Location','/'),('Set-Cookie',f'{self.cookie_name()}={SESSION}; HttpOnly; SameSite=Strict; Path=/'))); return
        if not self.authenticated(): self.send_login(); return
        self.send_page()
    def do_POST(self):
        if not self.valid_host() or self.path!='/': self.send_error(403); return
        origin=self.headers.get('Origin')
        if origin and origin not in (f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'): self.send_error(403); return
        if not self.authenticated(): self.send_login(); return
        try:
            length=int(self.headers.get('Content-Length','0'))
            if length<1 or length>65536: self.send_error(413); return
            body=self.rfile.read(length).decode('utf-8')
            v={k:vals[-1] for k,vals in parse_qs(body).items()}
            if not same(v.get('csrf',''),TOKEN): self.send_error(403); return
        except (ValueError,OSError): self.send_error(400); return
        if not BUSY.acquire(blocking=False):
            self.send_page('다른 작업이 실행 중입니다. 끝난 뒤 다시 시도하세요.',409); return
        try: message=operate(v)
        except KeyError as e: message='작업 실패: 필수 항목이 비어 있습니다: '+str(e.args[0])
        except (ValueError,OSError,RuntimeError) as e:
            # Avoid echoing arbitrary request data back to the browser.
            message='작업 실패: '+str(e)
        finally: BUSY.release()
        self.send_page(message)

class Server(ThreadingHTTPServer):
    daemon_threads=True

def serve(port=8765):
    if not 1 <= port <= 65535: raise ValueError('Invalid port')
    server=Server(('127.0.0.1',port),Handler)
    print(f'Local UI: http://127.0.0.1:{server.server_port}/?token={ACCESS} (Ctrl+C to stop)',flush=True)
    print('This address grants access to the UI. Do not share it.',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        server.server_close()
        if BUSY.locked(): print('Waiting for the running operation to finish...',flush=True)
        with BUSY: pass  # lets it remove its temporary files
