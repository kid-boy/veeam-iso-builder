# Test results — 2026-12-13

Environment: Linux Debian 13 (container, non-root), Python 3, xorriso 1.5.6, OpenSSL. GitHub Actions also passed on Ubuntu 22.04 and Ubuntu 24.04 hosted runners and in a Debian 12 container (validated in the private development repository). A dedicated bare-metal Debian 12 host was not tested. VSA, VIA, and Windows test media and credentials were synthetic. The Ubuntu test also used the genuine Ubuntu Server 24.04.3 amd64 ISO. No ISO or generated answer files were shipped to GitHub.

| Category | Result | Coverage / limitation |
|---|---|---|
| Unit Test | PASS | Configuration validation, password hashing, required license flag, MAC and IP validation, rejection of overwrite; covered through automated tests |
| Integration Test | PASS | `install.sh`, default local GUI, `run.sh --help`, settings, catalog add/scan/export/import/remove, duplicate detection and integrity re-check, loopback GUI, host/CSRF rejection |
| ISO Structure Test | PASS | Generated VSA and VIA `cidata` with expected filenames, Windows answer ISO using a synthetic VBR XML fixture, a synthetic Ubuntu Server fixture and a real Ubuntu Server 24.04.3 amd64 ISO remaster. Read back staged files and compare bytes. BIOS/UEFI El Torito entry types preserved for both fixtures. The genuine Ubuntu source matched its published SHA-256 `c3514bf0056180d09376462a7a1b4f213c1d6e8ea67fae5c25099c6fd3d8274b`; the test output was 3,302,621,184 bytes with SHA-256 `c71f97911254828593fdddb04bb3a99c075800792b340c447b65cd58cfda7199`. |
| VM Boot Test | PARTIAL PASS | Genuine custom Ubuntu Server ISO reached its GRUB menu in disposable QEMU 10.0.13 VMs with SeaBIOS and OVMF UEFI. No writable disks or network were attached. The UEFI VM also reached the Linux kernel and live init; installation was not run. No Veeam VM boot was performed. |
| Actual Veeam Installation Test | NOT RUN | No Veeam product ISO was provided. No VSA, VIA or Windows VBR installation claim is made. |

Execute locally:

```bash
./install.sh
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v
./run.sh --help
```

Repeat actual product tests on isolated disposable VMs after obtaining official media; VSA/VIA installation can erase target disks. Confirm first configuration, MFA registration, timezone, networking, source hashes, and (for Windows) the installer exit status. Continue validation through Ubuntu kernel startup and complete installation; no Veeam product has been booted.
