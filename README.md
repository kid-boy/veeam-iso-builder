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

- **Source Media Manager**: ISO 파일 또는 폴더 재귀 등록, 목록 조회·삭제, JSON/CSV 가져오기·내보내기, 중복 탐지, 크기 및 SHA-256 확인. 목록에서 지워도 원본 파일은 삭제하지 않습니다.
- **ISO 분석**: 볼륨 이름과 El Torito BIOS/UEFI 부팅 항목을 확인합니다. 제품 종류는 파일명과 볼륨 이름을 이용한 *추정*이며 자동 판별 결과만으로 제품이나 버전을 확정할 수 없습니다.
- **VSA/VIA**: Veeam 문서에 나온 별도 `cidata` Seed ISO를 각각 생성합니다. 원본 Appliance ISO는 수정하지 않습니다.
- **Windows VBR**: 사용자가 준비한 Veeam 13 원본의 응답 파일 템플릿을 사용해 PostgreSQL 기반 설치용 응답 미디어를 생성합니다. MSSQL 선택 및 설치 기능은 없습니다.
- **Ubuntu Server**: 원본에 `autoinstall.yaml`을 추가한 새 ISO를 생성하고 BIOS/UEFI 부팅 항목을 확인합니다. Veeam Appliance에는 이 방식을 사용하지 않습니다.
- **CLI와 웹 UI**: 동일한 생성 엔진을 사용합니다. 웹 UI는 `127.0.0.1`에만 바인딩됩니다.

## 요구사항 및 설치

대상 환경은 Ubuntu Server 22.04/24.04, Debian 12입니다. GitHub Actions에서 Ubuntu 22.04·24.04 및 Debian 12 컨테이너 테스트가 통과했습니다. Python 3.10 이상, `python3-venv`, OpenSSL, **xorriso**가 필요합니다.

```bash
git clone https://github.com/kid-boy/veeam-iso-builder.git
cd veeam-iso-builder
chmod +x install.sh run.sh
./install.sh
```

시스템 패키지가 없다면 먼저 설치하거나, sudo를 사용할 수 있는 환경에서 다음 명령을 실행하세요.

```bash
./install.sh --install-system
```

프로그램 실행과 ISO 생성에는 일반 사용자 권한을 사용합니다.

## 실행

```bash
./run.sh
```

브라우저에서 `http://127.0.0.1:8765/`를 엽니다. GUI 없는 원격 Linux 서버라면 사용자 PC에서 SSH 포트 포워딩을 사용하세요.

```bash
ssh -L 8765:127.0.0.1:8765 user@server
```

그 후 사용자 PC 브라우저에서 `http://127.0.0.1:8765/`에 접속합니다. CLI 도움말은 다음과 같습니다.

```bash
./run.sh --help
./run.sh media --help
./run.sh appliance --help
```

웹 서버에는 외부 사용자 인증 기능이 없습니다. 네트워크에 직접 노출하지 마세요.

## ISO 등록 및 목록 관리

```bash
# Linux 서버에서 접근 가능한 파일과 폴더 경로를 입력합니다.
./run.sh media add /srv/iso/ubuntu-server.iso
./run.sh media scan /mnt/nas/isos
./run.sh media list
./run.sh media inspect /srv/iso/ubuntu-server.iso
./run.sh media verify /srv/iso/ubuntu-server.iso
./run.sh media export /tmp/iso-catalog.json
./run.sh media import /tmp/iso-catalog.json
./run.sh media remove /srv/iso/ubuntu-server.iso
```

`verify`는 등록 당시 계산한 해시와 현재 파일을 비교합니다. 제품사가 제공한 공식 체크섬과의 비교는 사용자가 별도로 수행하세요. ISO 목록을 가져올 때는 해당 파일을 다시 읽어 해시를 계산합니다. GUI의 경로는 **브라우저를 연 PC가 아니라 프로그램을 실행하는 Linux 서버**의 경로입니다.

`settings`에서 다운로드 파일을 둘 폴더, 원본 보관 폴더, 커스텀 OS 결과, 응답 ISO 결과 및 임시 폴더 경로를 지정할 수 있습니다. 지정만으로 파일을 자동 복사하거나 이동하지 않습니다.

```bash
./run.sh settings --set downloads /srv/iso-downloads
./run.sh settings --set output /srv/iso-output
./run.sh settings --set temporary /srv/iso-tmp
```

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

MAC은 **설치 대상의 NIC** 주소입니다. Veeam 문서는 정적 IP를 MAC으로 매칭하므로, 첫 번째 NIC를 자동 추측하지 않습니다. DHCP가 기본입니다. 시간대는 `Asia/Seoul`이며 NTP 서버는 강제로 지정하지 않습니다. MFA는 최초 로그인에서 등록합니다.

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

- **Unit / Integration**: 10개 자동 테스트 통과. 설치·실행, ISO 목록과 SHA-256, 경로 변경, 입력 검증, GUI 보안 검사를 포함합니다.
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
