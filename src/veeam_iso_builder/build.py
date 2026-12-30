from __future__ import annotations
import json
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path
from .iso import create_data_iso, extract_iso_file, remaster_ubuntu
from .profiles import (build_appliance_files, build_windows_autounattend, configure_vbr_answer_file,
                       hash_password, parse_answer_xml, read_answer_xml, reject_unused_network,
                       validate_network, validate_timezone)
from .state import record

@contextmanager
def recorded(event: str, output: Path):
    """Log the outcome. A failure keeps only its type: messages can quote input."""
    path = str(Path(output).expanduser().absolute())
    try:
        yield
    except Exception as e:
        try: record(event, 'failed: '+type(e).__name__, path)
        except OSError: pass  # keep the original error
        raise
    record(event, 'success', path)

def appliance(output: Path, kind: str, config: dict) -> Path:
    with recorded('build-'+kind.lower(), output):
        files = build_appliance_files(appliance=kind, **config)
        return create_data_iso(output, files, 'cidata')

def add_first_logon(source: str) -> str:
    """Schedule the VBR script after a Windows administrator logs on.

    Windows may still request elevation. This does not configure automatic login.
    """
    import xml.etree.ElementTree as ET
    ns = "urn:schemas-microsoft-com:unattend"
    wcm = "http://schemas.microsoft.com/WMIConfig/2002/State"
    ET.register_namespace("", ns); ET.register_namespace("wcm", wcm)
    root = ET.fromstring(source)
    n = lambda tag: "{"+ns+"}"+tag
    settings = next((x for x in root.findall(n('settings')) if x.get('pass') == 'oobeSystem'), None)
    if settings is None: settings = ET.SubElement(root, n('settings'), {'pass':'oobeSystem'})
    shell = next((x for x in settings.findall(n('component')) if x.get('name') == 'Microsoft-Windows-Shell-Setup'), None)
    if shell is None:
        shell = ET.SubElement(settings, n('component'), {'name':'Microsoft-Windows-Shell-Setup','processorArchitecture':'amd64','publicKeyToken':'31bf3856ad364e35','language':'neutral','versionScope':'nonSxS'})
    if shell.find(n('FirstLogonCommands')) is not None:
        raise ValueError('Windows answer already contains FirstLogonCommands; integrate the command manually.')
    cmds = ET.SubElement(shell, n('FirstLogonCommands'))
    cmd = ET.SubElement(cmds, n('SynchronousCommand'), {'{'+wcm+'}action':'add'})
    ET.SubElement(cmd,n('Order')).text = '1'
    ET.SubElement(cmd,n('Description')).text = 'Start VBR silent install from attached answer media'
    ET.SubElement(cmd,n('CommandLine')).text = "powershell.exe -NoProfile -NonInteractive -Command \"$p=Get-PSDrive -PSProvider FileSystem | Where-Object {Test-Path ($_.Root+'install-vbr.cmd')} | Select-Object -First 1; if ($p) { & ($p.Root+'install-vbr.cmd') } else { exit 2 }\""
    return ET.tostring(root, encoding='unicode', xml_declaration=True)

def windows(output: Path, vbr_source: Path | None, template: Path | None,
            windows_answer: Path | None, *, accept_veeam: bool, accept_windows: bool, first_logon: bool = False) -> Path:
    with recorded('build-windows', output):
        return _windows(output, vbr_source, template, windows_answer, accept_veeam, accept_windows, first_logon)

def _windows(output, vbr_source, template, windows_answer, accept_veeam, accept_windows, first_logon) -> Path:
    if not accept_veeam or not accept_windows:
        raise ValueError('Accept both Microsoft and Veeam license terms to create this media.')
    if bool(vbr_source) == bool(template): raise ValueError('Select exactly one VBR ISO or VBR 13 template')
    with tempfile.TemporaryDirectory(prefix='vbr-answer-') as td:
        d = Path(td)
        input_file = d/'template.xml'
        if vbr_source:
            extract_iso_file(vbr_source, '/Setup/Silent/AnswerFiles/VBR/VbrAnswerFile_install.xml', input_file)
        else:
            input_file.write_bytes(read_answer_xml(template))
        out = d/'answer.xml'
        configure_vbr_answer_file(input_file, out, accept_licenses=True)
        if windows_answer:
            raw = read_answer_xml(windows_answer)
            root = parse_answer_xml(raw)
            source = raw.decode('utf-8-sig')
            if root.tag != '{urn:schemas-microsoft-com:unattend}unattend':
                raise ValueError('Autounattend.xml is not a Windows unattended answer file.')
        else:
            source = build_windows_autounattend(accept_eula=True)
        if first_logon:
            source = add_first_logon(source)
        cmd = '''@echo off\r
setlocal EnableExtensions\r
set "ANSWER=%~dp0VbrAnswerFile_install.xml"\r
set "INSTALLER="\r
for %%D in (D E F G H I J K L M N O P Q R S T U V W X Y Z) do if exist "%%D:\\Setup\\Silent\\Veeam.Silent.Install.exe" set "INSTALLER=%%D:\\Setup\\Silent\\Veeam.Silent.Install.exe"\r
if not defined INSTALLER (echo Mount the original Veeam 13 ISO first. & exit /b 2)\r
"%INSTALLER%" /AnswerFile "%ANSWER%"\r
exit /b %ERRORLEVEL%\r
'''
        readme = ('Windows Setup and VBR 13 answer media. Mount the original Windows and Veeam ISOs separately.\n'
                  'If you did not supply your own complete Autounattend.xml, finish Windows Setup interactively.\n'
                  'Sign in locally with an administrator account, run install-vbr.cmd elevated.\n'
                  'Veeam must not be run as LocalSystem or NetworkService. See the project README.\n')
        return create_data_iso(output, {'Autounattend.xml':source, 'VbrAnswerFile_install.xml':out.read_text(encoding='utf-8'), 'install-vbr.cmd':cmd, 'README.txt':readme}, 'VEEAM_ANSWER')

SSH_KEY = re.compile(r'(?:ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp(?:256|384|521)|sk-ssh-ed25519@openssh\.com|sk-ecdsa-sha2-nistp256@openssh\.com) [A-Za-z0-9+/]{40,}={0,3}(?: [^\r\n]*)?')

def ubuntu_config(hostname: str, username: str, password: str, packages: list[str],
                  static_ip: str = '', mac: str = '', gateway: str = '', dns: list[str] | None = None,
                  timezone: str = 'Asia/Seoul', ssh_keys: list[str] | None = None) -> str:
    if not re.fullmatch(r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?', hostname): raise ValueError('Invalid hostname')
    if not re.fullmatch(r'[a-z_][a-z0-9_-]{0,30}', username): raise ValueError('Invalid username')
    if len(password) < 12: raise ValueError('Use a password of at least 12 characters')
    if any(not re.fullmatch(r'[a-z0-9][a-z0-9+.-]*', p) for p in packages): raise ValueError('Invalid package name')
    validate_timezone(timezone)
    reject_unused_network(static_ip, mac.strip(), gateway.strip(), dns)
    keys = [k.strip() for k in (ssh_keys or []) if k.strip()]
    if not all(SSH_KEY.fullmatch(k) for k in keys):
        # Do not echo the value: it could be a private key given by mistake.
        raise ValueError('Invalid SSH public key. Use the .pub file, one key per line.')
    data = {'version':1, 'identity':{'hostname':hostname, 'username':username, 'password':hash_password(password)},
            'timezone':timezone, 'packages': packages}
    if keys: data['ssh'] = {'install-server':True, 'authorized-keys':keys, 'allow-pw':False}
    if static_ip.strip():
        if ':' in static_ip: raise ValueError('Only IPv4 static networks are currently supported')
        address, gw, servers = validate_network(static_ip, mac, gateway, dns or [], same_family_dns=False)
        nic = {'match':{'macaddress':mac.strip().lower()}, 'addresses':[address],
               'routes':[{'to':'default','via':gw}]}
        if servers: nic['nameservers'] = {'addresses':servers}
        data['network'] = {'version':2,'ethernets':{'nic0':nic}}
    # JSON is valid YAML; direct-on-media format works with 22.04 and later.
    return json.dumps(data, ensure_ascii=False, indent=2)+'\n'

def ubuntu(source: Path, output: Path, config: dict) -> Path:
    with recorded('build-ubuntu', output):
        return remaster_ubuntu(source, output, ubuntu_config(**config))
