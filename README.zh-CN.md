# Veeam ISO Builder

[한국어](README.md) · [English](README.en.md)

这是一个用于在 Linux 上管理 ISO 源文件并为 Veeam 13 创建应答介质的**非官方社区项目**，与 Veeam 或 Microsoft 没有隶属或背书关系。当前为预览版本：尚未使用真实 Veeam ISO 完成产品安装验证。

> **磁盘清除风险：** VSA/VIA 的无人值守 `install` 可能清除目标机器上的所有磁盘。如果安装 ISO 和 `cidata` 仍然连接，再次从安装介质启动时可能无需确认便重新安装。请使用隔离的空白虚拟机，并在安装后移除两个 ISO。

## 由使用者自行下载源介质

本项目不提供或自动下载厂商 ISO 和许可证。请从 [Veeam Product Downloads](https://www.veeam.com/downloads.html)、Microsoft 或 [Ubuntu 官方发布站点](https://releases.ubuntu.com/)自行合法获取介质，并将文件放在 Linux 主机可访问的位置。支持已经挂载的 USB、SMB 和 NFS 路径；不提供绕过厂商认证的功能。

## 功能

- 注册单个 ISO 或递归扫描目录；计算 SHA-256、识别重复项、导入/导出 JSON 或 CSV。删除目录项不会删除源文件。产品类型仅根据文件名和卷标推测。
- 分别创建 VSA 和 VIA 的 `cidata` 应答 ISO，不修改 Veeam 原始 Appliance ISO。
- 使用用户自备的 VBR 13 应答模板创建 Windows 安装应答介质，选择随附 PostgreSQL，不提供 MSSQL 选项。
- 创建包含根目录 `autoinstall.yaml` 的 Ubuntu Server 自定义 ISO，并使用 xorriso 保留引导结构。
- CLI 和本机浏览器界面共用同一引擎；程序不包含自动 ISO 下载器。

## 安装与运行

目标平台为 Ubuntu Server 22.04/24.04 和 Debian 12。GitHub Actions 已在 Ubuntu 22.04/24.04 runner 和 Debian 12 容器中通过测试。需要 Python 3.10+、`python3-venv`、OpenSSL 和 **xorriso**。

```bash
git clone https://github.com/kid-boy/veeam-iso-builder.git
cd veeam-iso-builder
chmod +x install.sh run.sh
./install.sh
# 如需使用 sudo 安装缺少的系统依赖：
# ./install.sh --install-system
./run.sh
```

在主机浏览器打开 `http://127.0.0.1:8765/`。对于无图形界面的服务器，可使用 `ssh -L 8765:127.0.0.1:8765 user@server`，然后在本机打开同一地址。Web 界面没有远程身份验证，不要直接暴露到网络。CLI 帮助：`./run.sh --help`。

## 管理 ISO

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

路径属于运行程序的 Linux 主机。`verify` 只比较注册时计算的哈希值；请自行对照厂商可信校验值。设置目录不会自动复制或移动文件。

## VSA / VIA

先阅读并接受 Veeam 和第三方许可证。交互式输入的密码以 `crypt(3)` 哈希形式写入 ISO；哈希仍属于敏感数据。首次登录时手动注册 MFA。

```bash
./run.sh appliance vsa --hostname lab-vsa --output /srv/iso/vsa-seed.iso --accept-licenses
./run.sh appliance via --hostname lab-via --output /srv/iso/via-seed.iso --accept-licenses
```

静态地址可使用 `--static-ip 192.0.2.10/24 --mac 00:50:56:00:00:01 --gateway 192.0.2.1 --dns 192.0.2.53`。MAC 必须是**目标网卡**的地址；程序不猜测第一块网卡。默认 DHCP，时区 Asia/Seoul，不强制指定 NTP 服务器。请在 UEFI VM 中分别挂载厂商 ISO 和 Seed ISO，安装后移除两者。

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

程序生成新的 ISO，并在介质根目录添加 `autoinstall.yaml`。Ubuntu 在修改磁盘前可能要求确认；如需跳过，请在启动时将 `autoinstall` 加入内核命令行。目前只支持可识别的 Ubuntu Server ISO，不支持 Debian preseed、Kickstart 或任意发行版。

## 验证范围与限制

Veeam 文档当前对应 **13.2.0.193**，尚未确认所有 13.x 构建的兼容性。源介质管理及 VSA/VIA/Windows 应答 ISO 的结构已通过模拟测试。基于真实 Ubuntu Server 24.04.3 制作的 ISO 已在 QEMU BIOS 和 UEFI 中进入 GRUB，UEFI 还进入了 Linux 初始启动阶段。尚未完成 Ubuntu 安装，也未验证真实 Veeam 安装或 Windows VBR 集成。存在引导条目并不代表 Secure Boot 一定兼容。

详情请参阅 [测试结果](docs/TEST_RESULTS.md)、[支持范围与官方文档](docs/SUPPORT_MATRIX.md)和[安全说明](SECURITY.md)。项目源代码采用 [MIT 许可证](LICENSE)；不包含厂商介质、许可证、密码或客户信息。
