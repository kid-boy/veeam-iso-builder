# Veeam ISO Builder

[한국어](README.md) · [简体中文](README.zh-CN.md)

An **unofficial community project** that creates response media for Veeam 13 installations and manages source ISO files on Linux. It is not affiliated with or endorsed by Veeam or Microsoft. This is a preview: no installation using an actual Veeam ISO has yet been validated.

> **Disk erasure:** VSA/VIA unattended `install` can erase all target disks. If the installer and `cidata` remain attached, booting the installer again can restart installation without confirmation. Use an empty, isolated VM and detach both ISOs after installation.

## Obtain source media yourself

The project does not distribute or automatically download vendor ISOs or licenses. Download the appropriate media yourself from [Veeam Product Downloads](https://www.veeam.com/downloads.html), Microsoft, or the [Ubuntu release site](https://releases.ubuntu.com/), then make the files accessible to the Linux host. Already-mounted USB, SMB and NFS paths are supported. No authentication portal bypass is provided.

## Features

- Register individual ISO files or scan directories; calculate SHA-256, identify duplicates, export/import JSON or CSV, and remove catalog entries without deleting source files. Filename/volume-based product identification is only a heuristic.
- Generate separate `cidata` ISO files for VSA and VIA. Original Veeam appliance ISOs are not modified.
- Create Windows response media using the VBR 13 answer-file template from your own Veeam ISO. Bundled PostgreSQL is selected; MSSQL is not offered.
- Generate an Ubuntu Server custom ISO with media-root `autoinstall.yaml` and xorriso boot-image replay.
- Use the same engine via CLI or a loopback-only browser UI. The application has no automatic ISO downloader.

## Install and run

Ubuntu Server 22.04/24.04 and Debian 12 are target platforms. GitHub Actions passed on Ubuntu 22.04/24.04 runners and in a Debian 12 container. Python 3.10+, `python3-venv`, OpenSSL and **xorriso** are required.

```bash
git clone https://github.com/kid-boy/veeam-iso-builder.git
cd veeam-iso-builder
chmod +x install.sh run.sh
./install.sh
# Install missing system packages when sudo is available:
# ./install.sh --install-system
./run.sh
```

Open `http://127.0.0.1:8765/` on the host. For a headless server, use `ssh -L 8765:127.0.0.1:8765 user@server` and open that address locally. The web UI has no remote authentication; do not expose it publicly. Use `./run.sh --help` for CLI commands.

## Manage media

```bash
./run.sh media add /srv/iso/source.iso
./run.sh media scan /mnt/nas/isos
./run.sh media list
./run.sh media inspect /srv/iso/source.iso
./run.sh media verify /srv/iso/source.iso
./run.sh media export /tmp/catalog.json
./run.sh media import /tmp/catalog.json
./run.sh media remove /srv/iso/source.iso
./run.sh settings --set output /srv/iso-output
```

Paths refer to the Linux machine running the application. `verify` compares with the hash calculated at registration; separately compare against trusted vendor checksums. Settings do not automatically copy or move files.

## VSA / VIA

Read and accept the Veeam and third-party licenses first. Passwords are prompted interactively and stored as `crypt(3)` hashes in the generated ISO; protect hashes as sensitive data. MFA is enrolled at first sign-in.

```bash
./run.sh appliance vsa --hostname lab-vsa --output /srv/iso/vsa-seed.iso --accept-licenses
./run.sh appliance via --hostname lab-via --output /srv/iso/via-seed.iso --accept-licenses
```

Static IP options include `--static-ip 192.0.2.10/24 --mac 00:50:56:00:00:01 --gateway 192.0.2.1 --dns 192.0.2.53`. The MAC must identify the **target** NIC; first-NIC enumeration is not assumed. DHCP is the default. Timezone defaults to Asia/Seoul; no NTP server is forced. Use a UEFI VM with the original vendor ISO and generated seed on separate CD/DVD drives, and remove both afterward.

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

The program creates a new ISO and adds `autoinstall.yaml` at its root. Ubuntu may request confirmation before modifying disks; to skip it add `autoinstall` to the boot kernel command line. This workflow is only for recognized Ubuntu Server ISOs; Debian preseed, Kickstart and arbitrary distributions are not implemented.

## Verification and limits

Veeam mechanisms were checked against documentation currently applying to **13.2.0.193**; compatibility with every 13.x build is not established. The source-media catalog and generated VSA/VIA/Windows answer ISO structures passed synthetic tests. A custom ISO built from genuine Ubuntu Server 24.04.3 reached GRUB in BIOS and UEFI QEMU VMs and reached Linux live init in UEFI. Full Ubuntu installation, actual Veeam installation and Windows VBR integration were not tested. Boot catalog entries alone do not prove Secure Boot compatibility.

See [test results](docs/TEST_RESULTS.md), [support matrix and official references](docs/SUPPORT_MATRIX.md), and [security](SECURITY.md). The project code is [MIT licensed](LICENSE); vendor media, license files, passwords and customer information are not included.
