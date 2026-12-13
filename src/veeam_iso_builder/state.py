from __future__ import annotations
import json
import os
from pathlib import Path

KEYS = ('downloads', 'sources', 'custom_os', 'output', 'temporary')

def config_dir() -> Path:
    return Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home()/'.config'))) / 'veeam-iso-builder'

def defaults() -> dict:
    base = Path(os.environ.get('XDG_DATA_HOME', str(Path.home()/'.local/share'))) / 'veeam-iso-builder'
    return {k: str(base/k) for k in KEYS}

def load_settings() -> dict:
    path = config_dir()/'settings.json'
    data = defaults()
    if path.exists():
        parsed = json.loads(path.read_text(encoding='utf-8'))
        data.update({k: v for k, v in parsed.items() if k in KEYS and isinstance(v, str)})
    return data

def save_settings(updates: dict) -> dict:
    if set(updates)-set(KEYS):
        raise ValueError('Unknown setting name.')
    data = load_settings()
    for k, val in updates.items():
        path = Path(val).expanduser().absolute()
        path.mkdir(parents=True, exist_ok=True)
        if not os.access(path, os.W_OK | os.X_OK):
            raise ValueError(f'Directory is not writable: {path}')
        data[k] = str(path)
    d = config_dir()
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = d/'settings.json'
    path.write_text(json.dumps(data, indent=2), encoding='utf-8')
    os.chmod(path, 0o600)
    return data

def record(event: str, status: str, output: str = '') -> None:
    # Secret values, URLs and command output are never logged.
    from datetime import datetime, timezone
    d = config_dir()
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    p = d/'history.jsonl'
    with p.open('a', encoding='utf-8') as f:
        f.write(json.dumps({'time': datetime.now(timezone.utc).isoformat(), 'event': event, 'status': status, 'output': output}, ensure_ascii=False)+'\n')
    os.chmod(p, 0o600)
