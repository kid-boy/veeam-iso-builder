# Veeam ISO Builder

[한국어](README.md) · [简体中文](README.zh-CN.md)

An **unofficial community project** that creates response media for Veeam 13 installations and manages source ISO files on Linux. It is not affiliated with or endorsed by Veeam or Microsoft. This is a preview: no installation using an actual Veeam ISO has yet been validated.

> **Disk erasure:** VSA/VIA unattended `install` can erase all target disks. If the installer and `cidata` remain attached, booting the installer again can restart installation without confirmation. Use an empty, isolated VM and detach both ISOs after installation.

## Obtain source media yourself

The project does not distribute or automatically download vendor ISOs or licenses. Download the appropriate media yourself from [Veeam Product Downloads](https://www.veeam.com/downloads.html), Microsoft, or the [Ubuntu release site](https://releases.ubuntu.com/), then make the files accessible to the Linux host. Already-mounted USB, SMB and NFS paths are supported. No authentication portal bypass is provided.

## Features

- Register individual ISO files or scan directories, skipping and reporting damaged files; calculate SHA-256, compare it with a vendor-published value, identify duplicates, export/import JSON or CSV, and remove catalog entries without deleting source files. Filename/volume-based product identification is only a heuristic.
- Generate separate `cidata` ISO files for VSA and VIA. Original Veeam appliance ISOs are not modified.
- Create Windows response media using the VBR 13 answer-file template from your own Veeam ISO. Bundled PostgreSQL is selected; MSSQL is not offered.
- Generate an Ubuntu Server custom ISO with media-root `autoinstall.yaml` and xorriso boot-image replay. Optionally install SSH public keys and disable SSH password login.
- Use the same engine via CLI or a loopback-only browser UI protected by a per-run access token. Successful and failed builds are listed by `./run.sh history` without passwords or error text. The application has no automatic ISO downloader.

## Linux host for the builder

For a new VM, start with **Ubuntu Server 24.04 LTS (amd64), 2 vCPUs, 4 GiB RAM and a 25 GiB system disk plus ISO storage**. This project recommendation assumes one build at a time. Allow another 10 GiB for one local Ubuntu source and output pair, then add space for every other image you keep.

| Builder OS | Base kernel series | Observed `uname -srm` in CI | CI Python |
|---|---|---|---|
| Ubuntu Server 24.04 LTS | 6.8 | `Linux 7.0.0-1020-azure x86_64` | 3.12.3 |
| Ubuntu Server 22.04 LTS | 5.15 | `Linux 6.8.0-1073-azure x86_64` | 3.10.12 |
| Debian 12 (Bookworm) | 6.1 | `Linux 7.0.0-1020-azure x86_64`¹ | 3.11.2 |

¹ Debian 12 ran in a container sharing the Ubuntu host kernel. Cloud and HWE kernels can differ from the base versions. Use a security-patched distribution kernel. The builder has no kernel version pin. ARM64 is unverified.

Kernel and test references · [Ubuntu](https://ubuntu.com/kernel/lifecycle) · [Debian](https://www.debian.org/News/2023/20230610) · [CI](https://github.com/kid-boy/veeam-iso-builder/actions/runs/49119089931) · [Test details](docs/TEST_RESULTS.md)

### Check the host before installation

```bash
grep -E '^(PRETTY_NAME|ID|VERSION_ID)=' /etc/os-release
uname -srm
nproc
free -h
df -h . "$HOME"
```

Read the distribution and release from `/etc/os-release`. The three fields in `uname -srm` identify the kernel name, release and machine architecture. Share this shorter output in public issues because `uname -a` includes the hostname. Check available CPUs with `nproc`, memory with `free -h` and available disk space with `df -h`. Minimal systems may need the optional `procps` package for `free`.

- **Response ISOs** contain small configuration files and, for Windows, a script. The original product media stay separate.
- **Ubuntu custom ISOs** require at least the source size plus 16 MiB free on the output filesystem to pass the space check. For a 4 GiB source, allow 5 GiB free for output and headroom, or about 9 GiB total when storing both on the same disk.
- **Paths** require read access to the source and write access to the output and temporary directories. Choose local ext4 or XFS for output. The builder uses hard links to prevent overwrites and file permissions to protect results. Check separate volumes with `df -h /path/to/output`.

### Required software and installation

An HTTPS clone needs Git and CA certificates. The builder uses Bash, Python 3.10 or newer with `python3-venv`, OpenSSL with `openssl passwd -6` and **xorriso**. It uses the Python standard library and runs without a local PostgreSQL server or a desktop.

On Ubuntu or Debian, install missing packages as an administrator.

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates bash python3 python3-venv openssl xorriso
```

Run the following as a regular user. If you already cloned the repository, `./install.sh --install-system` can install Python, venv, OpenSSL and xorriso and finish setup.

```bash
git clone https://github.com/kid-boy/veeam-iso-builder.git
cd veeam-iso-builder
chmod +x install.sh run.sh
./install.sh
```

### Verify the installation

Run these checks from the repository root before launching the web UI. The tests temporarily use local port `8765`.

```bash
.venv/bin/python --version
openssl version
xorriso -version
./run.sh --help
./run.sh settings
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v
```

Check the virtual environment's Python version and the configured paths. Expect 20 tests and `OK` with no skips. The suite uses synthetic media and does not verify a Veeam product installation.

## Run

```bash
./run.sh
```

Open the **complete address printed on the terminal**, including its token:

```text
Local UI: http://127.0.0.1:8765/<token, changes on every start>/ (Ctrl+C to stop)
```

The token is carried only in the address, not in a cookie. It stays visible in the address bar and browser history, so take care when sharing your screen. Opening the page without it shows a token prompt. After a restart, use the new address. For a headless server, run `ssh -L 8765:127.0.0.1:8765 user@server` and open the printed address locally; both port numbers must match. The token keeps other local users of the same host out of the UI, so do not share the address. Traffic is plain HTTP: do not expose the port to a network. One operation runs at a time. Use `./run.sh --help` for CLI commands.

## Manage media

```bash
./run.sh media add /srv/iso/source.iso
./run.sh media add /srv/iso/source.iso --sha256 <vendor SHA-256>
./run.sh media scan /mnt/nas/isos
./run.sh media list
./run.sh media inspect /srv/iso/source.iso
./run.sh media verify /srv/iso/source.iso
./run.sh media export /tmp/catalog.json
./run.sh media import /tmp/catalog.json
./run.sh media remove /srv/iso/source.iso
./run.sh settings --set output /srv/iso-output
```

Paths refer to the Linux machine running the application. `verify` compares with the hash calculated at registration. With `--sha256`, `add` and `verify` also require the vendor-published value, which you obtain from the vendor site: `add` refuses a mismatch, and `verify` prints `false` and exits with 2. `scan` and `import` skip unreadable entries, report them on standard error and exit with 2. Exported lists are readable only by their owner, and CSV values that a spreadsheet could run as formulas get a leading apostrophe. Settings do not automatically copy or move files.

## Target VM operating systems and resources

The Veeam figures below follow the requirements for build 13.2.0.193. Use a separate, empty VM. The original VSA and VIA images install Veeam JeOS directly. Skip any Ubuntu or Debian preinstallation on those targets.

| Installation target | CPU and memory | Disk and deployment |
|---|---|---|
| [VSA backup server](https://helpcenter.veeam.com/docs/vbr/userguide/system_requirements_backup_server.html?ver=13) | Standard minimum 8 vCPUs, 16 GB RAM (20 GB recommended) plus 500 MB per concurrent job | System and data disks of at least 240 GB each. A 480 GB system SSD is recommended for small environments |
| [VIA infrastructure server](https://helpcenter.veeam.com/docs/vbr/userguide/system_requirements_via.html?ver=13) | At least 2 vCPUs at 1 GHz or faster, 8 GB RAM | Standard deployment requires system and data disks of at least 120 GB each. See single-disk option below |
| [Windows VBR](https://helpcenter.veeam.com/docs/vbr/userguide/system_requirements_backup_server.html?ver=13) · suggested lab OS Windows Server 2022 or 2025 x64 | At least 8 vCPUs, 16 GB RAM (20 GB recommended) plus 500 MB per concurrent job | In addition to Windows and the database, budget 5 GB for VBR, at least 10 GB for logs, 10 GB per 100 VMs for the catalog and preferably at least 100 GB for Instant Recovery cache |
| [Ubuntu Server 24.04 LTS amd64](https://ubuntu.com/server/docs/reference/installation/system-requirements/) | Sample lab VM with 2 vCPUs and 4 GiB RAM | Allow a blank disk of 25 GiB or more. Boot tested with 24.04.3 |

- **VSA/VIA** require x86-64, UEFI and two virtual CD/DVD drives for this VM workflow. Additional disks can be erased too. Plan for at least 1 Gbps for on-site backup and replication.
- **VSA** allows 6 vCPUs and 16 GB RAM for small environments with up to five workloads. **VIA** allows omitting the second disk with `--via-single-disk`. Add backup storage after installation to use a single-disk appliance as a hardened repository.
- **Windows** requires Windows Installer 5.0 or later. Check VBR setup prerequisites including .NET Framework 4.8, .NET 10 runtimes and Visual C++ and use the bundled PostgreSQL. Allow additional space for the OS, database, updates and backups. Scale resources to workload concurrency.

## VSA / VIA

Read and accept the Veeam and third-party licenses first. Passwords are prompted interactively and stored as `crypt(3)` hashes in the generated ISO; protect hashes as sensitive data. MFA is enrolled at first sign-in.

```bash
./run.sh appliance vsa --hostname lab-vsa --output /srv/iso/vsa-seed.iso --accept-licenses
./run.sh appliance via --hostname lab-via --output /srv/iso/via-seed.iso --accept-licenses
```

Static IP options include `--static-ip 192.0.2.10/24 --mac 00:50:56:00:00:01 --gateway 192.0.2.1 --dns 192.0.2.53`. The MAC must identify the **target** NIC; first-NIC enumeration is not assumed. DHCP is the default. Generation stops if the gateway is outside the subnet, or if MAC, gateway or DNS is given without a static IP. Timezone defaults to Asia/Seoul; change it with `--timezone`. Add NTP servers with a repeatable `--ntp SERVER`; none is set by default. The field names (`ntp.servers`, `ntp.runSync`) match the [13.2 unattended deployment example on Veeam Community](https://community.veeam.com/blogs-and-podcasts-57/veeam-software-appliance-v13-2-unattended-deployment-14427), but have not been verified on a real appliance. A failed time sync may fail the initial configuration, so choose servers the target can reach. Use a UEFI VM with the original vendor ISO and generated seed on separate CD/DVD drives, and remove both afterward.

## Windows VBR

```bash
./run.sh windows --vbr-iso /srv/iso/veeam-vbr-13.iso \
  --output /srv/iso/windows-answer.iso --accept-veeam --accept-windows
```

The ISO contains separate Windows `Autounattend.xml`, Veeam `VbrAnswerFile_install.xml` and `install-vbr.cmd`. The built-in Windows answer is **partial**: finish Windows Setup interactively, or supply your own complete `--windows-answer`. Mount the original Windows and Veeam ISOs separately; log in locally as an administrator and run the command elevated. `--first-logon` attempts the command on first login but does not configure autologon; UAC may prompt, and real Windows integration is unverified. Do not run Veeam Silent Install as LocalSystem or NetworkService.

## Ubuntu Server

```bash
./run.sh ubuntu --source /srv/iso/ubuntu-24.04-server.iso \
  --output /srv/iso/ubuntu-custom.iso --hostname lab-ubuntu \
  --username labadmin --package openssh-server
```

For key-only SSH access, add a **public** key file such as `--ssh-key ~/.ssh/id_ed25519.pub`. This installs OpenSSH and disables SSH password login. Use `--timezone` to change the timezone.

The program creates a new ISO and adds `autoinstall.yaml` at its root. Ubuntu may request confirmation before modifying disks; to skip it add `autoinstall` to the boot kernel command line. This workflow is only for recognized Ubuntu Server ISOs; Debian preseed, Kickstart and arbitrary distributions are not implemented.

## Verification and limits

Veeam mechanisms were checked against documentation currently applying to **13.2.0.193**; compatibility with every 13.x build is not established. The source-media catalog and generated VSA/VIA/Windows answer ISO structures passed synthetic tests. A custom ISO built from genuine Ubuntu Server 24.04.3 reached GRUB in BIOS and UEFI QEMU VMs and reached Linux live init in UEFI. Full Ubuntu installation, actual Veeam installation and Windows VBR integration were not tested. Boot catalog entries alone do not prove Secure Boot compatibility.

See [test results](docs/TEST_RESULTS.md), [support matrix and official references](docs/SUPPORT_MATRIX.md), and [security](SECURITY.md). The project code is [MIT licensed](LICENSE); vendor media, license files, passwords and customer information are not included.
