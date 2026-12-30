# Test results

## Versions 0.3.0 and 0.3.1 — 2026-12-30

All 20 automated tests passed locally on Ubuntu 24.04.5 with Python 3.13.18 and xorriso 1.5.6. They add coverage for the web access token, file permissions, checksum comparison, partial scans, CSV export, network validation, SSH keys and answer-file parsing. Genuine Ubuntu media, VM boots and Veeam products were **not** retested for these versions.

The sections below record version 0.2.0, tested on 2026-12-13 with its 10 tests.

## Verified builder environments

Each row passed installation, CLI startup and 10 automated tests. The three public [GitHub Actions jobs](https://github.com/kid-boy/veeam-iso-builder/actions/runs/49119089931) record their versions under **Record builder environment**. These are observations from one run. Use a patched distribution kernel and packages on your own host.

| Environment | `uname -srm` | Python in venv | xorriso | OpenSSL |
|---|---|---|---|---|
| [Ubuntu 24.04.5 LTS runner](https://github.com/kid-boy/veeam-iso-builder/actions/runs/49119089931/job/151096017063) | `Linux 7.0.0-1020-azure x86_64` | 3.12.3 | 1.5.6 | 3.0.13 |
| [Ubuntu 22.04.5 LTS runner](https://github.com/kid-boy/veeam-iso-builder/actions/runs/49119089931/job/151096017179) | `Linux 6.8.0-1073-azure x86_64` | 3.10.12 | 1.5.4 | 3.0.2 |
| [Debian 12 container](https://github.com/kid-boy/veeam-iso-builder/actions/runs/49119089931/job/151096016863) | `Linux 7.0.0-1020-azure x86_64` | 3.11.2 | 1.5.4 | 3.0.22 |
| Debian 13 container, local non-root test | `Linux 6.18.64 x86_64` | 3.12.16 | 1.5.6 | 3.5.10 |

A container shares its host kernel. Debian 12 on a dedicated host and ARM64 remain untested. The local Debian 13 run used a user-installed xorriso binary and a separate Python runtime. Debian 13 remains outside the initial target list.

## Resource check with a genuine Ubuntu ISO

On the local Debian 13 host, a fresh installation, all 10 tests and a single Ubuntu Server 24.04.3 amd64 rebuild passed with CPU affinity restricted to two logical CPUs and a 2 GiB virtual address space limit per process. The limit applies individually to each process. Total host memory was unrestricted by this test. The README's **2 vCPUs and 4 GiB RAM** are a starting point for one build at a time. Minimum VM memory and parallel build performance have not been measured.

- The source occupied 3,303,444,480 bytes. The output occupied 3,302,621,184 bytes. Storing both used about 6.15 GiB, excluding the OS and other files.
- Both BIOS and UEFI boot entries were present in the output. The source SHA-256 was unchanged. This repeat build checked structure only. The QEMU results below came from a separate boot test.
- The output was created with mode `0600`. Password salts and ISO timestamps can change the output digest between runs.

## Test coverage

The automated suite uses synthetic media, templates and test credentials. The real Ubuntu image and VM boots were tested separately. No ISO or generated answer file was committed.

| Category | Result | Coverage / limitation |
|---|---|---|
| Unit Test | PASS | Configuration validation, password hashing, required license flag, MAC and IP validation, rejection of overwrite; covered through automated tests |
| Integration Test | PASS | `install.sh`, default local GUI, `run.sh --help`, settings, catalog add/scan/export/import/remove, duplicate detection and integrity re-check, loopback GUI, host/CSRF rejection |
| ISO Structure Test | PASS | Generated VSA and VIA `cidata` with expected filenames, Windows answer ISO using a synthetic VBR XML fixture, a synthetic Ubuntu Server fixture and a real Ubuntu Server 24.04.3 amd64 ISO remaster. Read back staged files and compare bytes. BIOS/UEFI El Torito entry types preserved for both fixtures. The genuine Ubuntu source matched its published SHA-256 `c3514bf0056180d09376462a7a1b4f213c1d6e8ea67fae5c25099c6fd3d8274b`; one test output was 3,302,621,184 bytes with SHA-256 `c71f97911254828593fdddb04bb3a99c075800792b340c447b65cd58cfda7199`. |
| VM Boot Test | PARTIAL PASS | Genuine custom Ubuntu Server ISO reached its GRUB menu in disposable QEMU 10.0.13 VMs with SeaBIOS and OVMF UEFI. No writable disks or network were attached. The UEFI VM also reached the Linux kernel and live init; installation was not run. No Veeam VM boot was performed. |
| Actual Veeam Installation Test | NOT RUN | No Veeam product ISO was provided. No VSA, VIA or Windows VBR installation claim is made. |

## Repeat the automated checks

Use the [Korean](../README.md), [English](../README.en.md) or [Chinese](../README.zh-CN.md) installation instructions to prepare the packages. Leave local port `8765` free for the GUI test.

```bash
./install.sh
grep -E '^(PRETTY_NAME|ID|VERSION_ID)=' /etc/os-release
uname -srm
.venv/bin/python --version
openssl version
xorriso -version
./run.sh --help
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v
```

Check for `Ran 20 tests` and `OK` without skipped tests. For public reports, omit hostnames, local paths, credentials, answer files and ISO images.

## Remaining installation checks

Use isolated, disposable VMs for product tests. VSA and VIA can erase all target disks. After obtaining official media, verify networking, time zone, first configuration and MFA. For Windows, record the VBR installer exit status and confirm PostgreSQL setup. Complete a full Ubuntu installation separately.
