from __future__ import annotations
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from .iso import inspect_iso, sha256
from .state import config_dir

class SourceProvider:
    """Subclass and register a provider to yield locally accessible ISO paths."""
    def paths(self, source: str):
        raise NotImplementedError

class FileProvider(SourceProvider):
    def paths(self, source: str):
        p = Path(source).expanduser().resolve(strict=True)
        if not p.is_file(): raise ValueError('Not a file.')
        yield p

class DirectoryProvider(SourceProvider):
    def paths(self, source: str):
        p = Path(source).expanduser().resolve(strict=True)
        if not p.is_dir(): raise ValueError('Not a directory.')
        # Files mounted by the user (USB, SMB, NFS) are read-only inputs here.
        yield from sorted(x for x in p.rglob('*') if x.is_file() and x.suffix.lower() == '.iso')

PROVIDERS = {'file': FileProvider(), 'directory': DirectoryProvider()}

def register_provider(name: str, provider: SourceProvider):
    if not isinstance(provider, SourceProvider): raise TypeError('Provider must inherit SourceProvider')
    PROVIDERS[name] = provider

def _classify(name: str, label: str, listing: str) -> str:
    text = (name+' '+label).lower()
    if 'veeam' in text and any(x in text for x in ('proxy','infrastructure','via')): return 'Veeam VIA (unverified)'
    if 'veeam' in text and any(x in text for x in ('appliance','vsa')): return 'Veeam VSA (unverified)'
    if 'veeam' in text: return 'Veeam (unverified)'
    if 'ubuntu' in text: return 'Ubuntu (unverified)'
    if 'debian' in text: return 'Debian (unverified)'
    if any(x in text for x in ('windows','win_server','server_2022','server_2025')): return 'Windows (unverified)'
    return 'Unknown'

class Catalog:
    def __init__(self, path: Path | None = None):
        self.path = path or config_dir()/'catalog.json'
        self.entries = json.loads(self.path.read_text(encoding='utf-8')) if self.path.exists() else []
        if not isinstance(self.entries, list): raise ValueError('Invalid catalog')

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temp = self.path.with_suffix('.tmp')
        temp.write_text(json.dumps(self.entries, indent=2, ensure_ascii=False), encoding='utf-8')
        os.chmod(temp, 0o600)
        os.replace(temp, self.path)

    def add(self, path: str, source: str = 'file') -> dict:
        p = Path(path).expanduser().resolve(strict=True)
        if not p.is_file() or p.suffix.lower() != '.iso': raise ValueError('Select a .iso file.')
        info = inspect_iso(p)  # rejects files that merely have an .iso suffix
        digest = sha256(p)
        for entry in self.entries:
            if entry['path'] == str(p):
                if entry['sha256'] != digest: raise ValueError('Registered source changed: verify or remove it before re-adding.')
                return entry
        duplicate = next((e['path'] for e in self.entries if e['sha256'] == digest), None)
        entry = {'path':str(p), 'filename':p.name, 'size':p.stat().st_size, 'sha256':digest, 'source':source,
                 'added_at':datetime.now(timezone.utc).isoformat(), 'label':info['volume_label'],
                 'bios':info['bios'], 'uefi':info['uefi'], 'type':_classify(p.name, info['volume_label'], info['filesystem_listing']),
                 'duplicate_of':duplicate}
        self.entries.append(entry)
        self.save()
        return entry

    def add_source(self, provider: str, source: str) -> list[dict]:
        if provider not in PROVIDERS: raise ValueError('Unknown source provider')
        return [self.add(str(p), provider) for p in PROVIDERS[provider].paths(source)]

    def remove(self, path: str):
        p = str(Path(path).expanduser().resolve())
        self.entries = [x for x in self.entries if x['path'] != p]
        self.save()  # NEVER removes the source file

    def verify(self, path: str) -> bool:
        p = str(Path(path).expanduser().resolve())
        e = next((x for x in self.entries if x['path'] == p), None)
        if not e: raise ValueError('Not in catalog')
        return Path(p).is_file() and sha256(Path(p)) == e['sha256']

    def export(self, path: Path):
        path = Path(path).expanduser().absolute()
        if path.exists(): raise FileExistsError(str(path))
        if path.suffix.lower() not in ('.json', '.csv'): raise ValueError('Choose .json or .csv')
        with path.open('x', encoding='utf-8', newline='') as f:
            if path.suffix.lower() == '.json': json.dump(self.entries, f, indent=2, ensure_ascii=False)
            elif path.suffix.lower() == '.csv':
                fields = ['path','filename','size','sha256','source','added_at','label','bios','uefi','type','duplicate_of']
                w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader(); w.writerows(self.entries)
            else: raise ValueError('Choose .json or .csv')

    def import_file(self, path: Path) -> list[dict]:
        path = Path(path)
        with path.open(encoding='utf-8', newline='') as f:
            items = json.load(f) if path.suffix.lower() == '.json' else list(csv.DictReader(f))
        if not isinstance(items, list): raise ValueError('Invalid catalog')
        # Inspect and hash from disk. Imported paths and checksums are not trusted.
        return [self.add(i['path'], 'import') for i in items]

