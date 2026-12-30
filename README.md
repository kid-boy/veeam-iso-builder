# Veeam ISO Builder

[English](README.en.md) · [简体中文](README.zh-CN.md)

Veeam 13 무인 설치에 사용할 응답 미디어를 Linux에서 생성하고 원본 ISO 목록을 관리하는 **비공식 커뮤니티 프로젝트**입니다. Veeam 또는 Microsoft의 공식 제품이 아니며, 각 회사와 제휴하거나 보증받지 않았습니다. Veeam과 기타 제품명은 각 권리자의 상표입니다.

> **실습용 미리보기입니다.** Veeam 원본 ISO로 실제 설치를 완료한 적은 아직 없습니다. 운영 환경에 사용하기 전에 격리된 VM에서 설치와 복구를 검증하세요.
>
> **디스크 삭제 주의:** VSA/VIA `install_mode: install`은 대상의 모든 디스크를 지울 수 있습니다. 설치 ISO와 `cidata` ISO를 연결한 채 설치 미디어로 다시 부팅하면 확인 없이 설치가 재시작될 수 있습니다. 전용 빈 VM에서 시험하고 설치 후 두 ISO를 분리하세요.

## 사용자가 원본 ISO를 직접 준비합니다

이 프로젝트는 Veeam, Windows, Ubuntu 원본 ISO와 라이선스를 제공하거나 자동 다운로드하지 않습니다. 사용자가 제품사에서 적법하게 직접 다운로드하고, 해당 Linux 서버가 접근할 수 있는 경로에 준비합니다.

- Veeam VSA, VIA, Windows VBR: [Veeam Product Downloads](https://www.veeam.com/downloads.html)에서 계정과 권한에 맞는 파일을 확보합니다.
- Windows Server: Microsoft에서 적법한 설치 미디어를 확보합니다.
- Ubuntu Server: [Ubuntu 공식 배포 페이지](https://releases.ubuntu.com/)에서 직접 다운로드합니다.

사용자가 직접 마운트한 USB·외장 디스크·SMB/NFS 경로도 등록할 수 있습니다. 제품 인증 포털 우회 기능은 없습니다.

## 주요 기능

- **Source Media Manager**: ISO 파일 또는 폴더 재귀 등록, 목록 조회·삭제, JSON/CSV 가져오기·내보내기, 중복 탐지, 크기 및 SHA-256 확인, 제품사 공식 SHA-256 비교. 폴더 검색이나 가져오기 중 손상된 파일은 건너뛰고 사유를 표시합니다. 목록에서 지워도 원본 파일은 삭제하지 않습니다.
- **ISO 분석**: 볼륨 이름과 El Torito BIOS/UEFI 부팅 항목을 확인합니다. 제품 종류는 파일명과 볼륨 이름을 이용한 *추정*이며 자동 판별 결과만으로 제품이나 버전을 확정할 수 없습니다.
- **VSA/VIA**: Veeam 문서에 나온 별도 `cidata` Seed ISO를 각각 생성합니다. 원본 Appliance ISO는 수정하지 않습니다.
- **Windows VBR**: 사용자가 준비한 Veeam 13 원본의 응답 파일 템플릿을 사용해 PostgreSQL 기반 설치용 응답 미디어를 생성합니다. MSSQL 선택 및 설치 기능은 없습니다.
- **Ubuntu Server**: 원본에 `autoinstall.yaml`을 추가한 새 ISO를 생성하고 BIOS/UEFI 부팅 항목을 확인합니다. SSH 공개키를 등록하고 SSH 비밀번호 로그인을 차단할 수 있습니다. Veeam Appliance에는 이 방식을 사용하지 않습니다.
- **CLI와 웹 UI**: 동일한 생성 엔진을 사용합니다. 웹 UI는 `127.0.0.1`에만 바인딩되며 실행할 때마다 바뀌는 접속 토큰이 필요합니다.
- **빌드 기록**: 성공과 실패를 모두 기록합니다. `./run.sh history`나 웹 UI에서 확인하며, 비밀번호와 오류 본문은 기록하지 않습니다.

## 빌더를 설치할 Linux 서버

새 VM에는 **Ubuntu Server 24.04 LTS (amd64), 2 vCPU, RAM 4 GiB, 시스템 디스크 25 GiB와 별도 ISO 공간**을 권장합니다. 한 번에 ISO 한 개를 만드는 경우의 프로젝트 권장값입니다. Ubuntu 원본 한 개와 결과물 한 개를 로컬에 함께 두려면 우선 10 GiB를 확보하고, 다른 ISO는 파일 크기만큼 추가하세요.

| 빌더 OS | 배포판 기본 커널 계열 | CI에서 확인한 `uname -srm` | CI Python |
|---|---|---|---|
| Ubuntu Server 24.04 LTS | 6.8 | `Linux 7.0.0-1020-azure x86_64` | 3.12.3 |
| Ubuntu Server 22.04 LTS | 5.15 | `Linux 6.8.0-1073-azure x86_64` | 3.10.12 |
| Debian 12 (Bookworm) | 6.1 | `Linux 7.0.0-1020-azure x86_64`¹ | 3.11.2 |

¹ Debian 12는 Ubuntu 호스트의 커널을 공유하는 컨테이너에서 검증했습니다. 배포판 기본 커널과 클라우드·HWE 커널은 다를 수 있습니다. 보안 업데이트를 적용한 배포판 커널을 사용하세요. 특정 커널 버전을 요구하지 않습니다. ARM64는 미검증입니다.

커널 및 검증 근거 · [Ubuntu](https://ubuntu.com/kernel/lifecycle) · [Debian](https://www.debian.org/News/2023/20230610) · [CI](https://github.com/kid-boy/veeam-iso-builder/actions/runs/49119089931) · [상세 테스트 결과](docs/TEST_RESULTS.md)

### 설치 전 환경 확인

```bash
grep -E '^(PRETTY_NAME|ID|VERSION_ID)=' /etc/os-release
uname -srm
nproc
free -h
df -h . "$HOME"
```

배포판과 버전은 `/etc/os-release`에서 확인합니다. `uname -srm`은 커널 이름·릴리스·아키텍처를 순서대로 표시합니다. `uname -a`에는 호스트명이 포함되므로 공개 이슈에는 `uname -srm` 결과를 사용하세요. `nproc`은 사용 가능한 CPU 수, `free -h`는 메모리, `df -h`는 파일시스템 여유 공간을 보여줍니다. 최소 설치 환경에서 `free`가 없으면 `procps` 패키지가 필요합니다.

- **응답 ISO**에는 설정 파일과 Windows용 실행 스크립트 등 작은 파일만 들어갑니다. VSA/VIA 및 Windows 원본 ISO를 복사하지 않습니다.
- **Ubuntu 커스텀 ISO**는 출력 파일시스템에 원본 크기 + 16 MiB 이상이 있어야 빌드를 시작합니다. 작업 여유분을 포함해 원본 4 GiB라면 출력용으로 5 GiB 이상을 비워 두세요. 같은 디스크에 원본도 보관하면 합계 약 9 GiB가 필요합니다.
- **저장 경로**는 원본 읽기, 출력·임시 폴더 쓰기 권한이 필요합니다. 결과물을 덮어쓰지 않도록 하드 링크를 사용하므로 출력에는 하드 링크와 파일 권한을 지원하는 로컬 ext4 또는 XFS를 권장합니다. 별도 볼륨은 `df -h /실제/출력/경로`로 확인하세요.

### 필수 소프트웨어와 설치

HTTPS로 복제할 때 Git과 CA 인증서가 필요합니다. 빌더는 Bash, Python 3.10 이상과 `python3-venv`, `openssl passwd -6`을 지원하는 OpenSSL, **xorriso**를 사용합니다. 별도 Python 패키지나 PostgreSQL 서버는 빌더에 설치할 필요가 없습니다. CLI는 데스크톱 없이 동작합니다.

Ubuntu/Debian에서 패키지가 부족하면 관리자 권한으로 준비합니다.

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates bash python3 python3-venv openssl xorriso
```

이후 일반 사용자로 실행하세요. Git으로 이미 복제했다면 `./install.sh --install-system`으로 Python, venv, OpenSSL, xorriso를 설치하고 초기 설정까지 진행할 수도 있습니다.

```bash
git clone https://github.com/kid-boy/veeam-iso-builder.git
cd veeam-iso-builder
chmod +x install.sh run.sh
./install.sh
```

### 설치 검증

웹 UI를 실행하기 전에 저장소 루트에서 확인하세요. 자동 테스트가 잠시 로컬 포트 `8765`를 사용합니다.

```bash
.venv/bin/python --version
openssl version
xorriso -version
./run.sh --help
./run.sh settings
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v
```

가상환경의 Python 버전과 실제 저장 경로를 확인하세요. 현재 버전은 테스트 20개를 모두 실행한 뒤 `OK`가 표시되면 정상입니다. 이 테스트는 모의 ISO로 빌더 동작을 검증합니다. 실제 Veeam 설치는 별도 검증이 필요합니다.

## 실행

```bash
./run.sh
```

터미널에 다음과 같이 접속 주소가 표시됩니다. **토큰이 포함된 주소 전체**를 브라우저에서 여세요.

```text
Local UI: http://127.0.0.1:8765/<실행할 때마다 바뀌는 토큰>/ (Ctrl+C to stop)
```

토큰은 주소에만 들어 있고 쿠키로 저장하지 않습니다. 주소창과 브라우저 방문 기록에 남으므로 화면을 공유할 때 주의하세요. 토큰 없이 접속하면 토큰 입력 화면이 나옵니다. 프로그램을 다시 시작하면 새 주소로 접속해야 합니다. GUI 없는 원격 Linux 서버라면 사용자 PC에서 SSH 포트 포워딩을 사용하세요.

```bash
ssh -L 8765:127.0.0.1:8765 user@server
```

그 후 사용자 PC 브라우저에서 터미널에 표시된 주소를 그대로 엽니다. 포트 포워딩의 양쪽 포트 번호는 같아야 합니다. CLI 도움말은 다음과 같습니다.

```bash
./run.sh --help
./run.sh media --help
./run.sh appliance --help
```

접속 토큰은 같은 Linux 서버의 다른 로컬 사용자가 웹 UI를 조작하지 못하게 막습니다. 토큰이 포함된 주소를 공유하지 마세요. 통신은 암호화되지 않은 HTTP이므로 네트워크에 직접 노출하지 말고 SSH 포트 포워딩을 사용하세요. 작업은 한 번에 하나씩 실행되며, 실행 중 다른 작업을 요청하면 안내 메시지가 나옵니다.

## ISO 등록 및 목록 관리

```bash
# Linux 서버에서 접근 가능한 파일과 폴더 경로를 입력합니다.
./run.sh media add /srv/iso/ubuntu-server.iso
./run.sh media add /srv/iso/ubuntu-server.iso --sha256 <제품사 공식 SHA-256>
./run.sh media scan /mnt/nas/isos
./run.sh media list
./run.sh media inspect /srv/iso/ubuntu-server.iso
./run.sh media verify /srv/iso/ubuntu-server.iso
./run.sh media export /tmp/iso-catalog.json
./run.sh media import /tmp/iso-catalog.json
./run.sh media remove /srv/iso/ubuntu-server.iso
```

`verify`는 등록 당시 계산한 해시와 현재 파일을 비교합니다. `--sha256`에 제품사가 공개한 값을 지정하면 그 값과도 비교합니다. `add`에서 값이 다르면 등록하지 않고, `verify`에서 다르면 `false`를 출력하고 종료 코드 2를 반환합니다. 공식 값은 제품사 사이트에서 직접 확인하세요. ISO 목록을 가져올 때는 해당 파일을 다시 읽어 해시를 계산합니다.

`scan`과 `import`는 읽을 수 없는 항목을 건너뛰고 나머지를 등록합니다. 건너뛴 항목은 표준 오류에 표시하며 종료 코드는 2입니다. 내보낸 목록은 소유자만 읽을 수 있고, CSV에서는 수식으로 해석될 수 있는 값 앞에 작은따옴표를 붙입니다. GUI의 경로는 **브라우저를 연 PC가 아니라 프로그램을 실행하는 Linux 서버**의 경로입니다.

`settings`에서 다운로드 파일을 둘 폴더, 원본 보관 폴더, 커스텀 OS 결과, 응답 ISO 결과 및 임시 폴더 경로를 지정할 수 있습니다. 지정만으로 파일을 자동 복사하거나 이동하지 않습니다.

```bash
./run.sh settings --set downloads /srv/iso-downloads
./run.sh settings --set output /srv/iso-output
./run.sh settings --set temporary /srv/iso-tmp
```

## 설치 대상 VM의 OS와 리소스

Veeam 제품 사양은 13.2.0.193 문서 기준입니다. 빌더와 분리된 빈 VM을 사용하세요. VSA와 VIA는 원본 ISO에 포함된 Veeam JeOS를 설치합니다. Ubuntu나 Debian을 미리 설치할 필요가 없습니다.

| 설치 대상 | CPU와 메모리 | 디스크 및 설치 조건 |
|---|---|---|
| [VSA 백업 서버](https://helpcenter.veeam.com/docs/vbr/userguide/system_requirements_backup_server.html?ver=13) | 기본 최소 8 vCPU, RAM 16 GB(20 GB 권장) + 동시 작업당 500 MB | 시스템·데이터 디스크 각각 최소 240 GB. 소규모 환경의 시스템 디스크는 480 GB SSD 권장 |
| [VIA 인프라 서버](https://helpcenter.veeam.com/docs/vbr/userguide/system_requirements_via.html?ver=13) | 최소 2 vCPU(1 GHz 이상), RAM 8 GB | 표준 구성은 시스템·데이터 디스크 각각 최소 120 GB. 단일 디스크 모드는 아래 참고 |
| [Windows VBR](https://helpcenter.veeam.com/docs/vbr/userguide/system_requirements_backup_server.html?ver=13) · 실습 권장 Windows Server 2022 또는 2025 x64 | 최소 8 vCPU, RAM 16 GB(20 GB 권장) + 동시 작업당 500 MB | Windows와 DB 외에 제품 5 GB, 로그 최소 10 GB, VM 100대당 카탈로그 10 GB, Instant Recovery 캐시 100 GB 이상 권장 |
| [Ubuntu Server 24.04 LTS amd64](https://ubuntu.com/server/docs/reference/installation/system-requirements/) | 실습 예시 2 vCPU, RAM 4 GiB | 빈 디스크 25 GiB 이상 권장. 24.04.3 ISO로 부팅 초기 단계까지 확인 |

- **VSA/VIA**는 x86-64, UEFI, 가상 CD/DVD 드라이브 2개를 준비하세요. 추가 디스크도 초기화될 수 있습니다. 현장 백업·복제 네트워크는 1 Gbps 이상을 계획하세요.
- **VSA**는 보호 대상이 5개 이하인 소규모 환경에 한해 6 vCPU와 RAM 16 GB로도 충분하다고 명시돼 있습니다. **VIA**는 `--via-single-disk`를 지정하면 두 번째 디스크를 생략할 수 있습니다. 이 구성으로 Hardened Repository를 사용하려면 설치 후 백업 스토리지를 추가하세요.
- **Windows**는 Windows Installer 5.0 이상을 확인하세요. VBR 설치 미디어의 필수 구성 요소(.NET Framework 4.8, .NET 10 런타임, Visual C++ 등)와 번들 PostgreSQL을 사용합니다. 용량은 OS, DB, 업데이트, 백업 데이터 및 동시 작업에 맞춰 추가하세요.

## VSA와 VIA Seed ISO 생성

Veeam 및 타사 라이선스를 확인하고 동의한 뒤 실행하세요. `veeamadmin`과 `veeamso`의 서로 다른 비밀번호를 프롬프트에 입력합니다.

```bash
./run.sh appliance vsa --hostname lab-vsa --output /srv/iso/lab-vsa-seed.iso --accept-licenses
./run.sh appliance via --hostname lab-via --output /srv/iso/lab-via-seed.iso --accept-licenses
```

고정 IP는 예를 들어 다음 옵션으로 지정합니다.

```bash
--static-ip 192.0.2.10/24 --mac 00:50:56:00:00:01 --gateway 192.0.2.1 --dns 192.0.2.53
```

MAC은 **설치 대상의 NIC** 주소입니다. Veeam 문서는 정적 IP를 MAC으로 매칭하므로, 첫 번째 NIC를 자동 추측하지 않습니다. DHCP가 기본입니다. 게이트웨이가 IP 대역 밖에 있거나, 고정 IP 없이 MAC·게이트웨이·DNS만 지정하면 생성을 중단합니다.

시간대 기본값은 `Asia/Seoul`입니다. 시간대와 NTP 서버를 바꾸려면 다음 옵션을 추가하세요. `--ntp`는 여러 번 지정할 수 있으며, 생략하면 NTP 설정을 넣지 않습니다. 항목 이름(`ntp.servers`, `ntp.runSync`)은 [Veeam 커뮤니티의 13.2 무인 배포 예시](https://community.veeam.com/blogs-and-podcasts-57/veeam-software-appliance-v13-2-unattended-deployment-14427)와 일치합니다. 실제 Appliance에서는 아직 검증하지 않았습니다. 시간 동기화에 실패하면 초기 설정도 실패할 수 있으므로, 설치 대상이 접근할 수 있는 NTP 서버를 지정하세요.

```bash
--timezone Asia/Seoul --ntp time1.example.com --ntp 192.0.2.123
```

MFA는 최초 로그인에서 등록합니다.

VM을 UEFI로 구성하고 첫 번째 CD/DVD에 Veeam 원본 ISO, 두 번째 CD/DVD에 생성한 `cidata` ISO를 연결합니다. 설치와 최초 설정을 마치면 두 ISO를 분리하고 응답 ISO를 안전하게 삭제하세요. 비밀번호는 평문 대신 `crypt(3)` 해시로 저장하지만 해시도 민감정보입니다.

## Windows VBR 응답 미디어

Veeam 13 원본 ISO 또는 원본 ISO의 `Setup/Silent/AnswerFiles/VBR/VbrAnswerFile_install.xml`을 직접 준비하세요.

```bash
./run.sh windows --vbr-iso /srv/iso/veeam-vbr-13.iso \
  --output /srv/iso/windows-answer.iso --accept-veeam --accept-windows
```

생성 미디어에는 Windows용 `Autounattend.xml`, Veeam용 `VbrAnswerFile_install.xml`, `install-vbr.cmd`가 각각 들어갑니다. 기본 Windows 응답 파일은 **시간대만 포함하는 부분 설정**입니다. Windows 설치를 직접 마치거나, 사용자가 준비한 완전한 응답 파일을 `--windows-answer`로 지정하세요.

Windows 원본, Veeam 원본, 응답 ISO를 각각 연결한 뒤 Windows에서 로컬 관리자 계정으로 로그인하고 `install-vbr.cmd`를 관리자 권한으로 실행합니다. `--first-logon`은 최초 로그인 시 설치 실행을 *시도*하는 옵션입니다. 이 옵션은 자동 로그인 계정을 만들지 않으며 UAC 확인이 나올 수 있고 실제 Windows에서 아직 검증되지 않았습니다. Veeam Silent Install은 LocalSystem 또는 NetworkService에서 실행할 수 없습니다.

## Ubuntu Server 커스텀 ISO

```bash
./run.sh ubuntu --source /srv/iso/ubuntu-24.04-server.iso \
  --output /srv/iso/ubuntu-custom.iso --hostname lab-ubuntu \
  --username labadmin --package openssh-server
```

SSH 키로만 접속하게 하려면 `--ssh-key ~/.ssh/id_ed25519.pub`처럼 **공개키** 파일을 추가합니다. OpenSSH 서버를 설치하고 SSH 비밀번호 로그인을 차단합니다. 시간대는 `--timezone`으로 바꿉니다.

원본 Ubuntu Server ISO에서 새 ISO를 만들고 미디어 루트에 `autoinstall.yaml`을 추가합니다. 기본적으로 Ubuntu 설치 중 디스크 변경 확인 화면이 나올 수 있습니다. 이를 건너뛰려면 부팅 시 커널 명령줄에 `autoinstall`을 추가해야 합니다. 사용자는 자신이 다운로드한 원본과 생성 결과의 사용 권한을 확인해야 합니다.

## 공식 지원 범위와 제한

| 항목 | 구분 | 상태 |
|---|---|---|
| VSA/VIA `cidata`와 별도 응답 파일 | Officially Supported | Veeam 13.2 문서에 명시. 실제 제품 설치는 미검증 |
| 비밀번호 `crypt(3)` 해시, MFA 최초 로그인 등록 | Officially Supported | 문서에 명시. 이 도구로 실제 Appliance 초기 설정은 미검증 |
| Windows VBR Silent Install 및 PostgreSQL | Officially Supported | 제품 문서에 명시. 기본 Windows 설치와 관리자 로그인은 수동 |
| Windows 최초 로그인 후 VBR 자동 실행 | Technically Possible | Microsoft 기능 사용. 실제 Windows/VBR 연동 미검증 |
| Ubuntu Server 커스텀 ISO | Technically Possible | 실제 ISO 생성, BIOS/UEFI GRUB 및 UEFI 커널 진입 확인. 설치 완료 미검증 |
| Veeam Appliance ISO 리마스터링 | Not Officially Supported | 제공하지 않음 |
| Debian preseed, 다른 배포판, 완전 자동 Windows 설치 | Not Verified | 현재 제공하지 않음 |

공식 문서는 현재 Veeam **13.2.0.193** 기준입니다. 13.0/13.1을 포함한 모든 13.x 빌드의 호환성을 확인한 것은 아닙니다. BIOS/UEFI 부팅 항목이 있다고 해서 Secure Boot 또는 실제 제품 설치 성공을 보장하지 않습니다.

## 테스트 결과

- **Unit / Integration**: 20개 자동 테스트 통과. 설치·실행, ISO 목록과 SHA-256, 경로 변경, 입력 검증, 접속 토큰을 비롯한 GUI 보안 검사를 포함합니다.
- **ISO Structure**: VSA/VIA Seed와 Windows 응답 ISO를 만들고 내부 파일을 다시 읽어 검증했습니다. Windows는 시험용 XML 템플릿을 사용했습니다.
- **VM Boot**: 실제 Ubuntu Server 24.04.3 원본으로 만든 ISO가 QEMU BIOS·UEFI에서 GRUB 메뉴에 진입했으며, UEFI는 커널과 초기 부팅 단계까지 확인했습니다.
- **실제 Veeam 설치**: 원본 ISO가 없어 수행하지 않았습니다.

상세 내용은 [테스트 결과](docs/TEST_RESULTS.md), [지원 범위](docs/SUPPORT_MATRIX.md), [보안 안내](SECURITY.md)를 확인하세요.

## 공식 문서

- [Veeam 13 VSA 무인 설치](https://helpcenter.veeam.com/docs/vbr/userguide/deployment_linux_automated_deployment.html?ver=13) · [VSA 응답 파일](https://helpcenter.veeam.com/docs/vbr/userguide/deployment_linux_silent_deploy_answer_file.html?ver=13)
- [Veeam 13 VIA 무인 설치](https://helpcenter.veeam.com/docs/vbr/userguide/linux_infrastructure_appliance_unattended.html?ver=13) · [VIA 응답 파일](https://helpcenter.veeam.com/docs/vbr/userguide/linux_infrastructure_appliance_answer_file.html?ver=13)
- [Veeam 13 Windows Silent Install](https://helpcenter.veeam.com/docs/vbr/userguide/silent_mode_vbr.html?ver=13)
- [Microsoft Windows Setup 자동화](https://learn.microsoft.com/windows-hardware/manufacture/desktop/automate-windows-setup?view=windows-11) · [FirstLogonCommands](https://learn.microsoft.com/windows-hardware/customize/desktop/unattend/microsoft-windows-shell-setup-firstlogoncommands)
- [Ubuntu autoinstall 설정 제공](https://canonical-subiquity.readthedocs-hosted.com/en/latest/tutorial/providing-autoinstall.html) · [빠른 시작](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/autoinstall-quickstart.html)

이 프로젝트의 소스 코드는 [MIT 라이선스](LICENSE)입니다. 제품 ISO, 제품 라이선스, 인증정보, 고객 정보는 저장소에 포함하지 않습니다.
