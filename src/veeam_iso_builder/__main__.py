from __future__ import annotations
import argparse
import getpass
import json
import sys
from pathlib import Path
from . import __version__, build
from .iso import inspect_iso
from .media import Catalog
from .state import load_history, load_settings, save_settings

def password(prompt: str) -> str:
    first = getpass.getpass(prompt+': ')
    if first != getpass.getpass('Confirm '+prompt+': '): raise ValueError('Passwords do not match')
    return first

def read_keys(paths):
    keys=[]
    for path in paths:
        lines=Path(path).expanduser().read_text(encoding='utf-8').splitlines()
        found=[x for x in lines if x.strip() and not x.lstrip().startswith('#')]
        if not found: raise ValueError('No SSH public key in '+str(path))
        keys+=found
    return keys

def parser():
    p = argparse.ArgumentParser(prog='veeam-iso-builder', description='Unofficial community project. Original vendor ISOs are not included.')
    p.add_argument('--version', action='version', version='%(prog)s '+__version__)
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('gui', help='Start the local web interface').add_argument('--port', type=int, default=8765)
    m=sub.add_parser('media', help='Manage source media'); msub=m.add_subparsers(dest='action', required=True)
    for action in ('add','scan','remove','verify','inspect','export','import'):
        x=msub.add_parser(action); x.add_argument('path')
        if action in ('add','verify'): x.add_argument('--sha256', default='', metavar='HEX', help='Also require this vendor-published SHA-256')
    msub.add_parser('list')
    h=sub.add_parser('history', help='Show recent builds, including failures'); h.add_argument('--limit', type=int, default=20)
    s=sub.add_parser('settings'); s.add_argument('--set', nargs=2, metavar=('KEY','PATH'), choices=None)
    b=sub.add_parser('appliance'); b.add_argument('kind', choices=['vsa','via']); b.add_argument('--output'); b.add_argument('--hostname', required=True)
    b.add_argument('--static-ip', default=''); b.add_argument('--mac', default=''); b.add_argument('--gateway', default=''); b.add_argument('--dns', action='append', default=[])
    b.add_argument('--via-single-disk', action='store_true'); b.add_argument('--via-role', choices=['vbproxy','veeam-lhr'], default='vbproxy'); b.add_argument('--timezone', default='Asia/Seoul'); b.add_argument('--ntp', action='append', default=[], metavar='SERVER'); b.add_argument('--accept-licenses', action='store_true')
    w=sub.add_parser('windows'); w.add_argument('--output'); group=w.add_mutually_exclusive_group(required=True); group.add_argument('--vbr-iso'); group.add_argument('--vbr-template'); w.add_argument('--windows-answer'); w.add_argument('--accept-veeam', action='store_true'); w.add_argument('--accept-windows', action='store_true'); w.add_argument('--first-logon', action='store_true', help='Try VBR install at first admin logon (UAC may prompt)')
    u=sub.add_parser('ubuntu'); u.add_argument('--source', required=True); u.add_argument('--output'); u.add_argument('--hostname', required=True); u.add_argument('--username', required=True); u.add_argument('--package', action='append', default=[]); u.add_argument('--static-ip', default=''); u.add_argument('--mac', default=''); u.add_argument('--gateway', default=''); u.add_argument('--dns', action='append', default=[]); u.add_argument('--timezone', default='Asia/Seoul'); u.add_argument('--ssh-key', action='append', default=[], metavar='PUBLIC_KEY_FILE', help='Install OpenSSH with these keys and disable SSH password login')
    return p

def main():
    args=parser().parse_args()
    try:
        if args.command == 'gui':
            from .web import serve
            serve(args.port); return
        if args.command == 'media':
            c=Catalog(); a=args.action
            if a=='list': result=c.entries
            elif a=='add': result=[c.add(args.path,'file',args.sha256)]
            elif a=='scan': result=c.add_source('directory',args.path)
            elif a=='remove': c.remove(args.path); result={'removed':args.path,'source_file_deleted':False}
            elif a=='verify':
                result={'matches':c.verify(args.path,args.sha256)}
                print(json.dumps(result, indent=2)); return 0 if result['matches'] else 2
            elif a=='inspect': result=inspect_iso(Path(args.path))
            elif a=='export': c.export(Path(args.path)); result={'exported':args.path}
            else: result=c.import_file(Path(args.path))
            if c.failures:
                print(json.dumps(result, indent=2, ensure_ascii=False))
                for f in c.failures: print(f"Skipped: {f['path']}: {f['error']}", file=sys.stderr)
                return 2
        elif args.command == 'history': result=load_history(args.limit)
        elif args.command == 'settings': result=save_settings({args.set[0]:args.set[1]}) if args.set else load_settings()
        elif args.command == 'appliance':
            cfg={'hostname':args.hostname,'veeamadmin_password':password('veeamadmin password'),'veeamso_password':password('veeamso password'), 'static_ip':args.static_ip,'first_nic_mac':args.mac,'gateway':args.gateway,'dns_servers':args.dns,'via_single_disk':args.via_single_disk,'via_role':args.via_role,'accept_licenses':args.accept_licenses,'timezone':args.timezone,'ntp_servers':args.ntp}
            result={'iso':str(build.appliance(Path(args.output or Path(load_settings()['output'])/(args.kind+'-seed.iso')), args.kind, cfg))}
        elif args.command == 'windows':
            result={'iso':str(build.windows(Path(args.output or Path(load_settings()['output'])/'windows-answer.iso'), Path(args.vbr_iso) if args.vbr_iso else None, Path(args.vbr_template) if args.vbr_template else None, Path(args.windows_answer) if args.windows_answer else None, accept_veeam=args.accept_veeam, accept_windows=args.accept_windows, first_logon=args.first_logon))}
        else:
            keys=read_keys(args.ssh_key)  # fail before asking for the password
            cfg={'hostname':args.hostname,'username':args.username,'password':password('Ubuntu account password'), 'packages':args.package,'static_ip':args.static_ip,'mac':args.mac,'gateway':args.gateway,'dns':args.dns,'timezone':args.timezone,'ssh_keys':keys}
            result={'iso':str(build.ubuntu(Path(args.source), Path(args.output or Path(load_settings()['custom_os'])/'ubuntu-custom.iso'), cfg))}
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (KeyboardInterrupt,EOFError):
        print('Cancelled.', file=sys.stderr); return 130
    except (ValueError,OSError,RuntimeError) as e:
        # Do not print request data, passwords, or ISO file contents.
        print('Error: '+str(e), file=sys.stderr); return 1

if __name__=='__main__': sys.exit(main())
