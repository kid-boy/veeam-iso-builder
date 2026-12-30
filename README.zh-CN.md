# Veeam ISO Builder

[한국어](README.md) · [English](README.en.md)

这是一个用于在 Linux 上管理 ISO 源文件并为 Veeam 13 创建应答介质的**非官方社区项目**，与 Veeam 或 Microsoft 没有隶属或背书关系。当前为预览版本：尚未使用真实 Veeam ISO 完成产品安装验证。

> **磁盘清除风险：** VSA/VIA 的无人值守 `install` 可能清除目标机器上的所有磁盘。如果安装 ISO 和 `cidata` 仍然连接，再次从安装介质启动时可能无需确认便重新安装。请使用隔离的空白虚拟机，并在安装后移除两个 ISO。

## 由使用者自行下载源介质

本项目不提供或自动下载厂商 ISO 和许可证。请从 [Veeam Product Downloads](https://www.veeam.com/downloads.html)、Microsoft 或 [Ubuntu 官方发布站点](https://releases.ubuntu.com/)自行合法获取介质，并将文件放在 Linux 主机可访问的位置。支持已经挂载的 USB、SMB 和 NFS 路径；不提供绕过厂商认证的功能。

## 功能

- 注册单个 ISO 或递归扫描目录，跳过并报告损坏的文件；计算 SHA-256、与厂商公布的校验值比较、识别重复项、导入/导出 JSON 或 CSV。删除目录项不会删除源文件。产品类型仅根据文件名和卷标推测。
- 分别创建 VSA 和 VIA 的 `cidata` 应答 ISO，不修改 Veeam 原始 Appliance ISO。
- 使用用户自备的 VBR 13 应答模板创建 Windows 安装应答介质，选择随附 PostgreSQL，不提供 MSSQL 选项。
- 创建包含根目录 `autoinstall.yaml` 的 Ubuntu Server 自定义 ISO，并使用 xorriso 保留引导结构。可选择写入 SSH 公钥并禁用 SSH 密码登录。
- CLI 和本机浏览器界面共用同一引擎；浏览器界面需要每次启动时更换的访问令牌。`./run.sh history` 显示成功和失败的构建记录，不含密码或错误正文。程序不包含自动 ISO 下载器。

## 运行构建工具的 Linux 主机

新建虚拟机时，建议选择 **Ubuntu Server 24.04 LTS (amd64)、2 个 vCPU、4 GiB 内存、25 GiB 系统盘，并为 ISO 单独预留空间**。这是本项目针对一次构建一个镜像的建议配置。若在本地同时保留一个 Ubuntu 源镜像和一个输出镜像，建议先预留 10 GiB。其他镜像按实际大小另计。

| 构建主机操作系统 | 发行版初始内核系列 | CI 实测 `uname -srm` | CI Python |
|---|---|---|---|
| Ubuntu Server 24.04 LTS | 6.8 | `Linux 7.0.0-1020-azure x86_64` | 3.12.3 |
| Ubuntu Server 22.04 LTS | 5.15 | `Linux 6.8.0-1073-azure x86_64` | 3.10.12 |
| Debian 12 (Bookworm) | 6.1 | `Linux 7.0.0-1020-azure x86_64`¹ | 3.11.2 |

¹ Debian 12 测试在容器中运行，与 Ubuntu 宿主机共用内核。云环境或 HWE 内核可能与发行版初始内核不同。请使用已安装安全更新的发行版内核。构建工具不限定具体内核版本。ARM64 尚未验证。

内核与测试依据 · [Ubuntu](https://ubuntu.com/kernel/lifecycle) · [Debian](https://www.debian.org/News/2023/20230610) · [CI](https://github.com/kid-boy/veeam-iso-builder/actions/runs/49119089931) · [详细测试结果](docs/TEST_RESULTS.md)

### 安装前检查

```bash
grep -E '^(PRETTY_NAME|ID|VERSION_ID)=' /etc/os-release
uname -srm
nproc
free -h
df -h . "$HOME"
```

通过 `/etc/os-release` 查看发行版和版本。`uname -srm` 依次显示内核名称、内核发行版本和硬件架构。由于 `uname -a` 包含主机名，提交公开问题时建议使用 `uname -srm`。使用 `nproc`、`free -h` 和 `df -h` 分别检查可用 CPU 数量、内存和磁盘空间。精简系统若缺少 `free`，可安装 `procps`。

- **应答 ISO** 仅包含小型配置文件，Windows 版本还包含脚本等辅助文件。原始安装介质保持独立。
- **Ubuntu 自定义 ISO** 的输出文件系统必须至少有源镜像大小加 16 MiB 的可用空间，才能通过构建前检查。以 4 GiB 源镜像为例，建议为输出预留 5 GiB。若源文件和输出文件在同一磁盘上，两者合计约需 9 GiB。
- **目录权限** 要求源文件可读，输出目录和临时目录可写。推荐使用本地 ext4 或 XFS。程序通过硬链接防止覆盖文件，并通过文件权限保护镜像。可用 `df -h /path/to/output` 检查单独挂载的输出卷。

### 必需软件与安装

通过 HTTPS 克隆需要 Git 和 CA 证书。构建工具需要 Bash、Python 3.10 或更高版本、`python3-venv`、支持 `openssl passwd -6` 的 OpenSSL 和 **xorriso**。无需额外安装第三方 Python 包或 PostgreSQL 服务。命令行可在没有桌面的服务器上运行。

在 Ubuntu 或 Debian 上使用管理员权限补齐缺少的软件包。

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates bash python3 python3-venv openssl xorriso
```

以下命令请以普通用户身份执行。如果已克隆仓库，也可以通过 `./install.sh --install-system` 安装 Python、venv、OpenSSL 和 xorriso，并完成初始化。

```bash
git clone https://github.com/kid-boy/veeam-iso-builder.git
cd veeam-iso-builder
chmod +x install.sh run.sh
./install.sh
```

### 验证安装

启动 Web 界面前，请在仓库根目录执行检查。自动测试会短暂占用本机端口 `8765`。

```bash
.venv/bin/python --version
openssl version
xorriso -version
./run.sh --help
./run.sh settings
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v
```

请确认虚拟环境中的 Python 版本和实际存储路径。当前版本应完成 20 项测试，显示 `OK` 且无跳过项。测试使用模拟介质，不验证实际的 Veeam 产品安装。

## 运行

```bash
./run.sh
```

请在浏览器中打开**终端显示的完整地址**（包含令牌）：

```text
Local UI: http://127.0.0.1:8765/<每次启动都会变化的令牌>/ (Ctrl+C to stop)
```

令牌只包含在地址中，不会保存为 Cookie。它会显示在地址栏并保留在浏览器历史记录中，共享屏幕时请注意。未带令牌访问时会显示令牌输入页面。重新启动后请使用新地址。对于无图形界面的服务器，可使用 `ssh -L 8765:127.0.0.1:8765 user@server`，然后在本机打开终端显示的地址，两端端口号必须相同。令牌用于阻止同一主机上的其他本地用户操作界面，请勿分享该地址。通信为未加密的 HTTP，不要直接暴露到网络。同一时间只执行一项操作。CLI 帮助：`./run.sh --help`。

## 管理 ISO

```bash
./run.sh media add /srv/iso/source.iso
./run.sh media add /srv/iso/source.iso --sha256 <厂商 SHA-256>
./run.sh media scan /mnt/nas/isos
./run.sh media list
./run.sh media inspect /srv/iso/source.iso
./run.sh media verify /srv/iso/source.iso
./run.sh media export /tmp/catalog.json
./run.sh media import /tmp/catalog.json
./run.sh media remove /srv/iso/source.iso
./run.sh settings --set output /srv/iso-output
```

路径属于运行程序的 Linux 主机。`verify` 比较注册时计算的哈希值。使用 `--sha256` 时，`add` 和 `verify` 还会与厂商公布的值比较，该值请从厂商网站获取：不一致时 `add` 拒绝注册，`verify` 输出 `false` 并返回退出码 2。`scan` 和 `import` 会跳过无法读取的条目，在标准错误中列出，并返回退出码 2。导出的列表仅所有者可读；CSV 中可能被当作公式的值前会加单引号。设置目录不会自动复制或移动文件。

## 安装目标虚拟机的操作系统与资源

以下 Veeam 配置依据 13.2.0.193 的官方文档。请使用独立的空白虚拟机。VSA 和 VIA 原始镜像自带 Veeam JeOS，无需预装 Ubuntu 或 Debian。

| 安装目标 | CPU 与内存 | 磁盘与安装条件 |
|---|---|---|
| [VSA 备份服务器](https://helpcenter.veeam.com/docs/vbr/userguide/system_requirements_backup_server.html?ver=13) | 常规配置至少 8 个 vCPU、16 GB 内存（建议 20 GB），每个并发作业另加 500 MB | 系统盘和数据盘各至少 240 GB。小型环境建议使用 480 GB SSD 作为系统盘 |
| [VIA 基础架构服务器](https://helpcenter.veeam.com/docs/vbr/userguide/system_requirements_via.html?ver=13) | 至少 2 个 vCPU（1 GHz 或更高）、8 GB 内存 | 标准部署要求系统盘和数据盘各至少 120 GB。单盘部署见下文 |
| [Windows VBR](https://helpcenter.veeam.com/docs/vbr/userguide/system_requirements_backup_server.html?ver=13) · 实验环境建议使用 Windows Server 2022 或 2025 x64 | 至少 8 个 vCPU、16 GB 内存（建议 20 GB），每个并发作业另加 500 MB | 除 Windows 和数据库外，产品需 5 GB，日志至少 10 GB，目录每 100 台虚拟机需 10 GB，即时恢复缓存建议至少 100 GB |
| [Ubuntu Server 24.04 LTS amd64](https://ubuntu.com/server/docs/reference/installation/system-requirements/) | 实验配置示例为 2 个 vCPU、4 GiB 内存 | 建议使用至少 25 GiB 的空白磁盘。已用 24.04.3 镜像验证启动 |

- **VSA/VIA** 虚拟机无人值守安装需要 x86-64、UEFI 和两个虚拟 CD/DVD 驱动器。其他磁盘也可能被清除。本地备份和复制网络应至少达到 1 Gbps。
- **VSA** 在不超过 5 个工作负载的小型环境中可使用 6 个 vCPU 和 16 GB 内存。**VIA** 使用 `--via-single-disk` 时可省略第二块磁盘。若要将单盘设备用作加固型存储库，需在安装后添加备份存储。
- **Windows** 需要 Windows Installer 5.0 或更高版本。请检查 VBR 安装所需的 .NET Framework 4.8、.NET 10 运行时和 Visual C++ 等组件，并使用随附的 PostgreSQL。请为操作系统、数据库、更新及备份数据另留空间，并根据并发作业数调整资源。

## VSA / VIA

先阅读并接受 Veeam 和第三方许可证。交互式输入的密码以 `crypt(3)` 哈希形式写入 ISO；哈希仍属于敏感数据。首次登录时手动注册 MFA。

```bash
./run.sh appliance vsa --hostname lab-vsa --output /srv/iso/vsa-seed.iso --accept-licenses
./run.sh appliance via --hostname lab-via --output /srv/iso/via-seed.iso --accept-licenses
```

静态地址可使用 `--static-ip 192.0.2.10/24 --mac 00:50:56:00:00:01 --gateway 192.0.2.1 --dns 192.0.2.53`。MAC 必须是**目标网卡**的地址；程序不猜测第一块网卡。默认使用 DHCP。如果网关不在子网内，或未指定静态 IP 却指定了 MAC、网关或 DNS，程序会停止生成。默认时区为 Asia/Seoul，可用 `--timezone` 更改。可多次使用 `--ntp SERVER` 添加 NTP 服务器；默认不设置。字段名（`ntp.servers`、`ntp.runSync`）与 [Veeam 社区的 13.2 无人值守部署示例](https://community.veeam.com/blogs-and-podcasts-57/veeam-software-appliance-v13-2-unattended-deployment-14427)一致，但尚未在真实 Appliance 上验证。时间同步失败可能导致初始配置失败，请指定目标机器可以访问的服务器。请在 UEFI VM 中分别挂载厂商 ISO 和 Seed ISO，安装后移除两者。

## Windows VBR

```bash
./run.sh windows --vbr-iso /srv/iso/veeam-vbr-13.iso \
  --output /srv/iso/windows-answer.iso --accept-veeam --accept-windows
```

生成的 ISO 分别包含 Windows `Autounattend.xml`、Veeam `VbrAnswerFile_install.xml` 和 `install-vbr.cmd`。内置 Windows 应答仅包含**部分设置**：请手动完成 Windows 安装，或通过 `--windows-answer` 提供完整应答文件。分别挂载 Windows 和 Veeam 原始 ISO，以本地管理员登录，并以管理员权限运行脚本。`--first-logon` 可尝试在首次登录后运行脚本，但不会设置自动登录，UAC 可能要求确认，且实际 Windows 集成尚未验证。Veeam Silent Install 不能以 LocalSystem 或 NetworkService 运行。

## Ubuntu Server

```bash
./run.sh ubuntu --source /srv/iso/ubuntu-24.04-server.iso \
  --output /srv/iso/ubuntu-custom.iso --hostname lab-ubuntu \
  --username labadmin --package openssh-server
```

如需仅用密钥登录 SSH，可添加**公钥**文件，例如 `--ssh-key ~/.ssh/id_ed25519.pub`。程序会安装 OpenSSH 并禁用 SSH 密码登录。可用 `--timezone` 更改时区。

程序生成新的 ISO，并在介质根目录添加 `autoinstall.yaml`。Ubuntu 在修改磁盘前可能要求确认；如需跳过，请在启动时将 `autoinstall` 加入内核命令行。目前只支持可识别的 Ubuntu Server ISO，不支持 Debian preseed、Kickstart 或任意发行版。

## 验证范围与限制

Veeam 文档当前对应 **13.2.0.193**，尚未确认所有 13.x 构建的兼容性。源介质管理及 VSA/VIA/Windows 应答 ISO 的结构已通过模拟测试。基于真实 Ubuntu Server 24.04.3 制作的 ISO 已在 QEMU BIOS 和 UEFI 中进入 GRUB，UEFI 还进入了 Linux 初始启动阶段。尚未完成 Ubuntu 安装，也未验证真实 Veeam 安装或 Windows VBR 集成。存在引导条目并不代表 Secure Boot 一定兼容。

详情请参阅 [测试结果](docs/TEST_RESULTS.md)、[支持范围与官方文档](docs/SUPPORT_MATRIX.md)和[安全说明](SECURITY.md)。项目源代码采用 [MIT 许可证](LICENSE)；不包含厂商介质、许可证、密码或客户信息。
