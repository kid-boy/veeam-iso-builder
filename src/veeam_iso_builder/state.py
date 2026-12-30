from __future__ import annotations
import json
import os
import tempfile
from pathlib import Path

KEYS = ('downloads', 'sources', 'custom_os', 'output', 'temporary')

def config_dir() -> Path:
    return Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home()/'.config'))) / 'veeam-iso-builder'

def private_config_dir() -> Path:
    d = config_dir()
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    return d

def write_private(path: Path, text: str) -> None:
    """Atomically replace a file. It is never readable by others, even briefly."""
    fd, name = tempfile.mkstemp(prefix='.'+path.name+'-', dir=path.parent)  # mode 0600
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f: f.write(text)
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise

def defaults() -> dict:
    base = Path(os.environ.get('XDG_DATA_HOME', str(Path.home()/'.local/share'))) / 'veeam-iso-builder'
    return {k: str(base/k) for k in KEYS}

def load_settings() -> dict:
    path = config_dir()/'settings.json'
    data = defaults()
    if path.exists():
        parsed = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(parsed, dict): raise ValueError('Invalid settings file: '+str(path))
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
    write_private(private_config_dir()/'settings.json', json.dumps(data, indent=2))
    return data

def record(event: str, status: str, output: str = '') -> None:
    # Secret values, URLs and command output are never logged.
    from datetime import datetime, timezone
    p = private_config_dir()/'history.jsonl'
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, 'a', encoding='utf-8') as f:
        os.fchmod(f.fileno(), 0o600)  # tighten files made by earlier versions
        f.write(json.dumps({'time': datetime.now(timezone.utc).isoformat(), 'event': event, 'status': status, 'output': output}, ensure_ascii=False)+'\n')

def load_history(limit: int = 20) -> list[dict]:
    if limit < 1: raise ValueError('Limit must be at least 1')
    p = config_dir()/'history.jsonl'
    if not p.exists(): return []
    result = []
    for line in p.read_text(encoding='utf-8', errors='replace').splitlines()[-limit:]:
        try: result.append(json.loads(line))
        except ValueError: continue  # e.g. a line cut short by a full disk
    return result
