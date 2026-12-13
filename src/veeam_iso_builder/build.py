from __future__ import annotations
import ipaddress
import json
import re
import tempfile
from pathlib import Path
from .iso import create_data_iso, extract_iso_file, remaster_ubuntu
from .profiles import (ProfileValidationError, build_appliance_files, build_windows_autounattend,
                       configure_vbr_answer_file, hash_password)
from .state import record

def appliance(output: Path, kind: str, config: dict) -> Path:
    files = build_appliance_files(appliance=kind, **config)
    result = create_data_iso(output, files, 'cidata')
    record('build-'+kind.lower(), 'success', str(result))
    return result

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
    if not accept_veeam or not accept_windows:
        raise ValueError('Accept both Microsoft and Veeam license terms to create this media.')
    if bool(vbr_source) == bool(template): raise ValueError('Select exactly one VBR ISO or VBR 13 template')
    with tempfile.TemporaryDirectory(prefix='vbr-answer-') as td:
        d = Path(td)
        input_file = d/'template.xml'
        if vbr_source:
            extract_iso_file(vbr_source, '/Setup/Silent/AnswerFiles/VBR/VbrAnswerFile_install.xml', input_file)
        else:
            input_file.write_bytes(Path(template).read_bytes())
        out = d/'answer.xml'
        configure_vbr_answer_file(input_file, out, accept_licenses=True)
        if windows_answer:
            import xml.etree.ElementTree as ET
            source = Path(windows_answer).read_text(encoding='utf-8-sig')
            root = ET.fromstring(source)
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
        result = create_data_iso(output, {'Autounattend.xml':source, 'VbrAnswerFile_install.xml':out.read_text(encoding='utf-8'), 'install-vbr.cmd':cmd, 'README.txt':readme}, 'VEEAM_ANSWER')
    record('build-windows', 'success', str(result))
    return result

def ubuntu_config(hostname: str, username: str, password: str, packages: list[str],
                  static_ip: str = '', mac: str = '', gateway: str = '', dns: list[str] | None = None) -> str:
    if not re.fullmatch(r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?', hostname): raise ValueError('Invalid hostname')
    if not re.fullmatch(r'[a-z_][a-z0-9_-]{0,30}', username): raise ValueError('Invalid username')
    if len(password) < 12: raise ValueError('Use a password of at least 12 characters')
    if any(not re.fullmatch(r'[a-z0-9][a-z0-9+.-]*', p) for p in packages): raise ValueError('Invalid package name')
    data = {'version':1, 'identity':{'hostname':hostname, 'username':username, 'password':hash_password(password)},
            'timezone':'Asia/Seoul', 'packages': packages}
    if static_ip:
        address = ipaddress.ip_interface(static_ip)
        if address.version != 4: raise ValueError('Only IPv4 static networks are currently supported')
        if not re.fullmatch(r'(?i)(?:[0-9a-f]{2}:){5}[0-9a-f]{2}', mac): raise ValueError('Specify a valid target MAC address')
        gw = ipaddress.ip_address(gateway)
        if gw.version != 4: raise ValueError('Invalid IPv4 gateway')
        servers = [str(ipaddress.ip_address(x)) for x in (dns or [])]
        nic = {'match':{'macaddress':mac.lower()}, 'addresses':[str(address)],
               'routes':[{'to':'default','via':str(gw)}]}
        if servers: nic['nameservers'] = {'addresses':servers}
        data['network'] = {'version':2,'ethernets':{'nic0':nic}}
    # JSON is valid YAML; direct-on-media format works with 22.04 and later.
    return json.dumps(data, ensure_ascii=False, indent=2)+'\n'

def ubuntu(source: Path, output: Path, config: dict) -> Path:
    result = remaster_ubuntu(source, output, ubuntu_config(**config))
    record('build-ubuntu', 'success', str(result))
    return result
