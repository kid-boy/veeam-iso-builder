from __future__ import annotations
import csv
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from .iso import inspect_iso, sha256
from .state import config_dir, write_private

def _csv_cell(value):
    """Keep spreadsheets from running a file name or volume label as a formula."""
    return "'"+value if isinstance(value, str) and value.startswith(('=','+','-','@','\t','\r')) else value

def normalize_sha256(value: str) -> str:
    value = value.strip().lower()
    if not re.fullmatch(r'[0-9a-f]{64}', value): raise ValueError('Expected SHA-256 must be 64 hexadecimal characters')
    return value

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

REQUIRED = ('path','filename','size','sha256','label','bios','uefi','type')

class Catalog:
    def __init__(self, path: Path | None = None):
        self.path = path or config_dir()/'catalog.json'
        self.entries = json.loads(self.path.read_text(encoding='utf-8')) if self.path.exists() else []
        if not isinstance(self.entries, list) or any(
                not isinstance(e, dict) or any(k not in e for k in REQUIRED) for e in self.entries):
            raise ValueError('Invalid catalog: '+str(self.path))
        self.failures: list[dict] = []  # files skipped by the last scan or import

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        write_private(self.path, json.dumps(self.entries, indent=2, ensure_ascii=False))

    def add(self, path: str, source: str = 'file', expected: str = '') -> dict:
        if expected: expected = normalize_sha256(expected)
        p = Path(path).expanduser().resolve(strict=True)
        if not p.is_file() or p.suffix.lower() != '.iso': raise ValueError('Select a .iso file.')
        info = inspect_iso(p)  # rejects files that merely have an .iso suffix
        digest = sha256(p)
        if expected and digest != expected: raise ValueError('SHA-256 does not match the expected value; not registered.')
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
        try: self.save()
        except BaseException:
            # A later save in the same batch must not persist an entry reported as failed.
            self.entries.pop()
            raise
        return entry

    def add_source(self, provider: str, source: str) -> list[dict]:
        if provider not in PROVIDERS: raise ValueError('Unknown source provider')
        if provider == 'file': return [self.add(str(p), provider) for p in PROVIDERS[provider].paths(source)]
        return self._add_each((str(p) for p in PROVIDERS[provider].paths(source)), provider)

    def _add_each(self, paths, source: str) -> list[dict]:
        """Register what is readable. One damaged file must not stop the rest."""
        self.failures = []; added = []
        for path in paths:
            try:
                if not isinstance(path, str) or not path: raise ValueError('Entry has no path')
                added.append(self.add(path, source))
            except (ValueError, OSError, RuntimeError) as e:
                self.failures.append({'path': path if isinstance(path, str) else None, 'error': str(e)})
        return added

    def remove(self, path: str):
        p = str(Path(path).expanduser().resolve())
        kept = [x for x in self.entries if x['path'] != p]
        if len(kept) == len(self.entries): raise ValueError('Not in catalog')
        self.entries = kept
        self.save()  # NEVER removes the source file

    def verify(self, path: str, expected: str = '') -> bool:
        """Compare with the registered hash and, if given, the vendor's published one."""
        if expected: expected = normalize_sha256(expected)
        p = str(Path(path).expanduser().resolve())
        e = next((x for x in self.entries if x['path'] == p), None)
        if not e: raise ValueError('Not in catalog')
        if not Path(p).is_file(): return False
        digest = sha256(Path(p))
        return digest == e['sha256'] and expected in ('', digest)

    def export(self, path: Path):
        path = Path(path).expanduser().absolute()
        if path.exists(): raise FileExistsError(str(path))
        if path.suffix.lower() not in ('.json', '.csv'): raise ValueError('Choose .json or .csv')
        # The list holds server paths, so only the owner may read it.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as f:
            if path.suffix.lower() == '.json': json.dump(self.entries, f, indent=2, ensure_ascii=False)
            else:
                fields = ['path','filename','size','sha256','source','added_at','label','bios','uefi','type','duplicate_of']
                w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader(); w.writerows({k: _csv_cell(v) for k, v in e.items()} for e in self.entries)

    def import_file(self, path: Path) -> list[dict]:
        path = Path(path).expanduser()
        with path.open(encoding='utf-8-sig', newline='') as f:
            items = json.load(f) if path.suffix.lower() == '.json' else list(csv.DictReader(f))
        if not isinstance(items, list): raise ValueError('Invalid catalog')
        # Inspect and hash from disk. Imported paths and checksums are not trusted.
        return self._add_each((i.get('path') if isinstance(i, dict) else None for i in items), 'import')

