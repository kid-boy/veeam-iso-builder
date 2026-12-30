"""xorriso-only ISO generation and inspection. Never modifies source images."""
from __future__ import annotations
import errno
import hashlib
import os
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

class ISOError(RuntimeError):
    pass

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def _run(args: list[str], cwd: Path | None = None) -> str:
    exe = shutil.which('xorriso')
    if not exe:
        raise ISOError('xorriso not found: install the xorriso package first.')
    p = subprocess.run([exe, '-no_rc', *args], cwd=cwd, text=True, errors='replace', stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode:
        # Do not include stdout/stderr: it can contain answer file contents.
        raise ISOError(f'xorriso failed (exit {p.returncode}); check input ISO and available space.')
    return p.stdout + '\n' + p.stderr

def inspect_iso(path: Path) -> dict:
    path = Path(path).expanduser().resolve(strict=True)
    if not path.is_file():
        raise ISOError('ISO path is not a file.')
    with path.open('rb') as f:
        # xorriso exits 0 for arbitrary files, so check the ISO 9660 signature first.
        f.seek(16 * 2048)
        if f.read(6)[1:] != b'CD001':
            raise ISOError('Not an ISO 9660 image.')
    pvd = _run(['-indev', str(path), '-pvd_info'])
    boot = _run(['-indev', str(path), '-report_el_torito', 'plain'])
    fs = _run(['-indev', str(path), '-ls', '/'])
    label = ''
    for line in pvd.splitlines():
        if 'Volume Id' in line:
            label = line.split(':', 1)[-1].strip().strip("'")
    # Detection is based on the report, not a guarantee that the image boots.
    bios = any('bios' in line.lower() and 'boot img' in line.lower() for line in boot.splitlines())
    uefi = any(('uefi' in line.lower() or 'efi' in line.lower()) and 'boot img' in line.lower() for line in boot.splitlines())
    return {'volume_label': label, 'bios': bios, 'uefi': uefi, 'boot_report': boot.strip(), 'filesystem_listing': fs.strip()}

def _install_output(temp: Path, output: Path, sensitive: bool) -> Path:
    if not temp.is_file() or temp.stat().st_size == 0:
        raise ISOError('xorriso did not produce an ISO.')
    if sensitive:
        os.chmod(temp, 0o600)
    else:
        os.chmod(temp, 0o644)
    # atomic no-replace: fails if another process created the output in the meantime
    try:
        os.link(temp, output)
    except OSError as e:
        if e.errno in (errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS):
            raise ISOError('Output filesystem does not support hard links; choose a local ext4 or XFS directory.') from e
        raise
    temp.unlink()
    return output

def _staging_dir() -> str:
    from .state import load_settings
    location = Path(load_settings()['temporary']).expanduser()
    location.mkdir(parents=True, exist_ok=True, mode=0o700)
    return str(location)

@contextmanager
def _temporary_image(output: Path):
    # Must be on output filesystem for an atomic no-replace hardlink.
    fd, name = tempfile.mkstemp(prefix='.veeam-output-', suffix='.iso', dir=output.parent)
    os.close(fd)
    image = Path(name)
    try:
        yield image
    finally:
        image.unlink(missing_ok=True)

def create_data_iso(output: Path, files: dict[str, str], label: str = 'cidata') -> Path:
    output = Path(output).expanduser().absolute()
    if output.exists():
        raise FileExistsError(f'Output already exists: {output}')
    if not files or any('/' in n or '\\' in n or n in ('.', '..') for n in files):
        raise ISOError('Invalid staging filenames.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.veeam-iso-', dir=_staging_dir()) as td, _temporary_image(output) as image:
        stage = Path(td)
        for name, content in files.items():
            p = stage / name
            p.write_text(content, encoding='utf-8')
            p.chmod(0o600)
        _run(['-as', 'mkisofs', '-output', str(image), '-volid', label, '-joliet', '-rock', *files], cwd=stage)
        inspect_iso(image)
        # Read back every file from the produced image and verify bytes.
        for i, (name, content) in enumerate(files.items()):
            extracted = stage / f'extracted-{i}'
            _run(['-osirrox', 'on', '-indev', str(image), '-extract', '/' + name, str(extracted)])
            if extracted.read_bytes() != content.encode('utf-8'):
                raise ISOError('Produced ISO content does not match the input.')
        return _install_output(image, output, True)

def extract_iso_file(source: Path, iso_path: str, dest: Path) -> None:
    _run(['-osirrox', 'on', '-indev', str(Path(source).resolve(strict=True)), '-extract', iso_path, str(dest)])
    if not dest.is_file():
        raise ISOError('Required file was not found in source ISO.')

def remaster_ubuntu(source: Path, output: Path, autoinstall: str) -> Path:
    source = Path(source).expanduser().resolve(strict=True)
    output = Path(output).expanduser().absolute()
    if output.exists():
        raise FileExistsError(f'Output already exists: {output}')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.ubuntu-iso-', dir=_staging_dir()) as td, _temporary_image(output) as image:
        tmp = Path(td)
        info = tmp / 'info'
        extract_iso_file(source, '/.disk/info', info)
        if not info.read_text(encoding='utf-8', errors='replace').lower().startswith('ubuntu-server'):
            # Some releases use 'Ubuntu-Server ...' rather than 'Ubuntu Server ...'.
            if not info.read_text(encoding='utf-8', errors='replace').lower().startswith('ubuntu server'):
                raise ISOError('Only Ubuntu Server installation ISOs are supported for remastering.')
        before_hash = sha256(source)
        before = inspect_iso(source)
        if not (before['bios'] or before['uefi']):
            raise ISOError('No recognized BIOS/UEFI boot entry; refusing to remaster.')
        cfg = tmp / 'autoinstall.yaml'
        cfg.write_text(autoinstall, encoding='utf-8')
        cfg.chmod(0o600)
        if shutil.disk_usage(output.parent).free < source.stat().st_size + 16 * 1024 * 1024:
            raise ISOError('Insufficient output disk space.')
        _run(['-indev', str(source), '-outdev', str(image), '-map', str(cfg), '/autoinstall.yaml', '-boot_image', 'any', 'replay', '-commit'])
        after = inspect_iso(image)
        if (before['bios'], before['uefi']) != (after['bios'], after['uefi']):
            raise ISOError('Boot entry platforms changed; discarding output.')
        check = tmp / 'check'
        extract_iso_file(image, '/autoinstall.yaml', check)
        if check.read_bytes() != cfg.read_bytes() or sha256(source) != before_hash:
            raise ISOError('Integrity verification failed.')
        return _install_output(image, output, True)
