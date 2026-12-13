from __future__ import annotations
import argparse
import getpass
import json
import sys
from pathlib import Path
from . import build
from .iso import inspect_iso, sha256
from .media import Catalog
from .state import KEYS, load_settings, save_settings

def password(prompt: str) -> str:
    first = getpass.getpass(prompt+': ')
    if first != getpass.getpass('Confirm '+prompt+': '): raise ValueError('Passwords do not match')
    return first

def parser():
    p = argparse.ArgumentParser(prog='veeam-iso-builder', description='Unofficial community project. Original vendor ISOs are not included.')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('gui', help='Start the local web interface').add_argument('--port', type=int, default=8765)
    m=sub.add_parser('media', help='Manage source media'); msub=m.add_subparsers(dest='action', required=True)
    for action in ('add','scan','remove','verify','inspect','export','import'):
        x=msub.add_parser(action); x.add_argument('path')
    msub.add_parser('list')
    s=sub.add_parser('settings'); s.add_argument('--set', nargs=2, metavar=('KEY','PATH'), choices=None)
    b=sub.add_parser('appliance'); b.add_argument('kind', choices=['vsa','via']); b.add_argument('--output'); b.add_argument('--hostname', required=True)
    b.add_argument('--static-ip', default=''); b.add_argument('--mac', default=''); b.add_argument('--gateway', default=''); b.add_argument('--dns', action='append', default=[])
    b.add_argument('--via-single-disk', action='store_true'); b.add_argument('--via-role', choices=['vbproxy','veeam-lhr'], default='vbproxy'); b.add_argument('--accept-licenses', action='store_true')
    w=sub.add_parser('windows'); w.add_argument('--output'); group=w.add_mutually_exclusive_group(required=True); group.add_argument('--vbr-iso'); group.add_argument('--vbr-template'); w.add_argument('--windows-answer'); w.add_argument('--accept-veeam', action='store_true'); w.add_argument('--accept-windows', action='store_true'); w.add_argument('--first-logon', action='store_true', help='Try VBR install at first admin logon (UAC may prompt)')
    u=sub.add_parser('ubuntu'); u.add_argument('--source', required=True); u.add_argument('--output'); u.add_argument('--hostname', required=True); u.add_argument('--username', required=True); u.add_argument('--package', action='append', default=[]); u.add_argument('--static-ip', default=''); u.add_argument('--mac', default=''); u.add_argument('--gateway', default=''); u.add_argument('--dns', action='append', default=[])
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
            elif a=='add': result=c.add_source('file',args.path)
            elif a=='scan': result=c.add_source('directory',args.path)
            elif a=='remove': c.remove(args.path); result={'removed':args.path,'source_file_deleted':False}
            elif a=='verify':
                result={'matches':c.verify(args.path)}
                print(json.dumps(result, indent=2)); return 0 if result['matches'] else 2
            elif a=='inspect': result=inspect_iso(Path(args.path))
            elif a=='export': c.export(Path(args.path)); result={'exported':args.path}
            else: result=c.import_file(Path(args.path))
        elif args.command == 'settings': result=save_settings({args.set[0]:args.set[1]}) if args.set else load_settings()
        elif args.command == 'appliance':
            cfg={'hostname':args.hostname,'veeamadmin_password':password('veeamadmin password'),'veeamso_password':password('veeamso password'), 'static_ip':args.static_ip,'first_nic_mac':args.mac,'gateway':args.gateway,'dns_servers':args.dns,'via_single_disk':args.via_single_disk,'via_role':args.via_role,'accept_licenses':args.accept_licenses}
            result={'iso':str(build.appliance(Path(args.output or Path(load_settings()['output'])/(args.kind+'-seed.iso')), args.kind, cfg))}
        elif args.command == 'windows':
            result={'iso':str(build.windows(Path(args.output or Path(load_settings()['output'])/'windows-answer.iso'), Path(args.vbr_iso) if args.vbr_iso else None, Path(args.vbr_template) if args.vbr_template else None, Path(args.windows_answer) if args.windows_answer else None, accept_veeam=args.accept_veeam, accept_windows=args.accept_windows, first_logon=args.first_logon))}
        else:
            cfg={'hostname':args.hostname,'username':args.username,'password':password('Ubuntu account password'), 'packages':args.package,'static_ip':args.static_ip,'mac':args.mac,'gateway':args.gateway,'dns':args.dns}
            result={'iso':str(build.ubuntu(Path(args.source), Path(args.output or Path(load_settings()['custom_os'])/'ubuntu-custom.iso'), cfg))}
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (ValueError,OSError,RuntimeError) as e:
        # Do not print request data, passwords, or ISO file contents.
        print('Error: '+str(e), file=sys.stderr); return 1

if __name__=='__main__': sys.exit(main())
