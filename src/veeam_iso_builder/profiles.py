from __future__ import annotations

import ipaddress
import json
import re
import secrets
import subprocess
import xml.etree.ElementTree as ET
import zoneinfo
from xml.parsers import expat
from pathlib import Path


MAX_XML_BYTES = 4 * 1024 * 1024
_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
HOSTNAME = re.compile(rf"{_LABEL}(?:\.{_LABEL})*")


class ProfileValidationError(ValueError):
    pass


def generate_mfa_secret() -> str:
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
    return "".join(secrets.choice(alphabet) for _ in range(16))


def validate_appliance_password(password: str, field_name: str) -> None:
    if len(password) < 15:
        raise ProfileValidationError(f"{field_name}: password must be at least 15 characters.")
    checks = [
        (r"[A-Z]", "one uppercase letter"),
        (r"[a-z]", "one lowercase letter"),
        (r"[0-9]", "one digit"),
        (r"[^A-Za-z0-9\s]", "one special character"),
    ]
    for pattern, label in checks:
        if not re.search(pattern, password):
            raise ProfileValidationError(f"{field_name}: password must contain {label}.")
    if re.search(r"[A-Z]{5}|[a-z]{5}|[0-9]{5}|[^A-Za-z0-9\s]{5}", password):
        raise ProfileValidationError(f"{field_name}: no more than four consecutive characters of the same class are allowed.")


def validate_mfa_secret(secret: str, field_name: str) -> None:
    if secret and not re.fullmatch(r"[A-Z2-7]{16}", secret):
        raise ProfileValidationError(f"{field_name}: MFA secret must be 16 Base32 characters (A-Z, 2-7).")


def validate_timezone(timezone: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_+.-]+(?:/[A-Za-z0-9_+.-]+)+", timezone):
        raise ProfileValidationError("Timezone must use a region/city value such as Asia/Seoul.")
    known = zoneinfo.available_timezones()  # empty when the host has no tzdata
    if known and timezone not in known:
        raise ProfileValidationError(f"Unknown timezone: {timezone}")
    return timezone


def validate_ntp_servers(servers: list[str]) -> list[str]:
    result = [x.strip() for x in servers if x.strip()]
    for server in result:
        try:
            ipaddress.ip_address(server)
            continue
        except ValueError:
            pass
        # All-numeric names are mistyped IPv4 addresses, not host names.
        if len(server) > 253 or not HOSTNAME.fullmatch(server) or re.fullmatch(r"[0-9.]+", server):
            raise ProfileValidationError(f"Invalid NTP server: {server}")
    return result


def parse_answer_xml(data: bytes) -> ET.Element:
    """Parse an answer file, refusing DTDs (entity expansion) and huge input."""
    if len(data) > MAX_XML_BYTES:
        raise ProfileValidationError("The answer file is too large.")

    def reject(*_args: object) -> None:
        raise ProfileValidationError("DOCTYPE declarations are not allowed in answer files.")

    checker = expat.ParserCreate()
    checker.StartDoctypeDeclHandler = reject
    try:
        checker.Parse(data, True)
        return ET.fromstring(data)
    except (expat.ExpatError, ET.ParseError, LookupError) as exc:
        raise ProfileValidationError(f"The answer file is not valid XML: {exc}") from exc


def read_answer_xml(path: Path) -> bytes:
    with Path(path).expanduser().open("rb") as f:
        return f.read(MAX_XML_BYTES + 1)


def reject_unused_network(static_ip: str, *values: object) -> None:
    """Without this check a forgotten static IP silently becomes DHCP."""
    if not static_ip.strip() and any(values):
        raise ProfileValidationError("MAC, gateway and DNS only apply to a static IP. Specify the static IP or leave them empty.")


def validate_network(ip_cidr: str, mac: str, gateway: str, dns_servers: list[str],
                     *, same_family_dns: bool = True) -> tuple[str, str, list[str]]:
    try:
        interface = ipaddress.ip_interface(ip_cidr)
    except ValueError as exc:
        raise ProfileValidationError(f"Invalid static IP/prefix: {exc}") from exc
    if not re.fullmatch(r"(?i)(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", mac.strip()):
        raise ProfileValidationError("Static IP configuration requires the first NIC MAC address in xx:xx:xx:xx:xx:xx format.")
    try:
        gw = ipaddress.ip_address(gateway.strip())
    except ValueError as exc:
        raise ProfileValidationError(f"Invalid gateway address: {exc}") from exc
    if gw.version != interface.version:
        raise ProfileValidationError("Gateway and IP address must use the same IP version.")
    if gw == interface.ip:
        raise ProfileValidationError("Gateway and static IP must be different addresses.")
    net = interface.network
    point_to_point = net.prefixlen >= net.max_prefixlen - 1
    if not point_to_point and not gw.is_link_local and gw not in net:
        raise ProfileValidationError(f"Gateway is outside the network {net}.")
    if interface.version == 4 and not point_to_point and interface.ip in (net.network_address, net.broadcast_address):
        raise ProfileValidationError("Static IP is the network or broadcast address.")
    parsed_dns: list[str] = []
    for value in dns_servers:
        try:
            parsed = ipaddress.ip_address(value.strip())
        except ValueError as exc:
            raise ProfileValidationError(f"Invalid DNS address '{value}': {exc}") from exc
        if same_family_dns and parsed.version != interface.version:
            raise ProfileValidationError("DNS and IP address must use the same IP version.")
        parsed_dns.append(str(parsed))
    return str(interface), str(gw), parsed_dns


def build_appliance_files(
    *,
    appliance: str,
    hostname: str,
    veeamadmin_password: str,
    veeamso_password: str,
    veeamadmin_mfa: str = "",
    veeamso_mfa: str = "",
    timezone: str = "Asia/Seoul",
    ntp_servers: list[str] | None = None,
    static_ip: str = "",
    first_nic_mac: str = "",
    gateway: str = "",
    dns_servers: list[str] | None = None,
    via_role: str = "vbproxy",
    via_iscsi: bool = False,
    via_single_disk: bool = False,
    accept_licenses: bool = False,
) -> dict[str, str]:
    kind = appliance.upper()
    if kind not in {"VSA", "VIA"}:
        raise ProfileValidationError("Appliance must be VSA or VIA.")
    if not accept_licenses:
        raise ProfileValidationError("Providing the VSA/VIA answer file accepts Veeam and third-party license agreements. Confirm acceptance before generating media.")
    if not (len(hostname) <= 63 and HOSTNAME.fullmatch(hostname)):
        raise ProfileValidationError("Hostname must be 1-63 characters, start and end with a letter or digit, and contain only letters, digits, dots, or hyphens.")
    validate_timezone(timezone)
    if kind == "VSA" and (via_single_disk or via_iscsi or via_role != "vbproxy"):
        raise ProfileValidationError("VIA role and disk options cannot be used with VSA.")
    reject_unused_network(static_ip, first_nic_mac.strip(), gateway.strip(), dns_servers)
    validate_appliance_password(veeamadmin_password, "veeamadmin")
    validate_appliance_password(veeamso_password, "veeamso")
    if veeamadmin_password == veeamso_password:
        raise ProfileValidationError("veeamadmin and veeamso passwords must be different.")
    validate_mfa_secret(veeamadmin_mfa, "veeamadmin MFA")
    validate_mfa_secret(veeamso_mfa, "veeamso MFA")

    answer: dict = {
        "veeamadmin": {"password": hash_password(veeamadmin_password), "isPasswordCrypted": True, "isMfaEnabled": True},
        "veeamso": {"password": hash_password(veeamso_password), "isPasswordCrypted": True, "isMfaEnabled": True, "isEnabled": True},
    }
    if veeamadmin_mfa:
        answer["veeamadmin"]["mfaSecretKey"] = veeamadmin_mfa
    if veeamso_mfa:
        answer["veeamso"]["mfaSecretKey"] = veeamso_mfa

    servers = validate_ntp_servers(ntp_servers or [])
    if servers:
        answer["ntp"] = {"servers": servers, "runSync": True}

    autoinstall_name = "veeam-vbr-autoinstall.json" if kind == "VSA" else "veeam-proxy-autoinstall.json"
    autoinstall: dict = {"install_mode": "install"}
    if kind == "VIA":
        if via_role not in {"vbproxy", "veeam-lhr"}:
            raise ProfileValidationError("VIA role must be vbproxy (Infrastructure Server) or veeam-lhr (Hardened Repository).")
        appliance_role = {"role": via_role}
        if via_iscsi:
            if via_role != "vbproxy":
                raise ProfileValidationError("The iSCSI/FC/NVMe-oF flag is only valid for the vbproxy role.")
            appliance_role["iSCSI"] = True
        answer["applianceRole"] = appliance_role
        if via_single_disk:
            autoinstall["is_singledisk"] = True

    answer_json = json.dumps(answer, indent=2, ensure_ascii=False)
    user_data = (
        "#cloud-config\n"
        f"timezone: {timezone}\n"
        "write_files:\n"
        "  - path: /opt/veeam/hostmanager/veeamhostmanager-init.cfg\n"
        "    permissions: '0600'\n"
        "    content: |\n"
        + "\n".join("      " + line for line in answer_json.splitlines())
        + "\n"
    )
    meta_data = f"instance-id: {kind.lower()}-{secrets.token_hex(6)}\nlocal-hostname: {hostname}\n"

    files = {
        autoinstall_name: json.dumps(autoinstall, indent=2, ensure_ascii=False) + "\n",
        "user-data": user_data,
        "meta-data": meta_data,
    }
    if static_ip.strip():
        ip_value, gateway_value, dns_values = validate_network(static_ip, first_nic_mac, gateway, dns_servers or [])
        network = {
            "version": 2,
            "ethernets": {
                "nic0": {
                    "match": {"macaddress": first_nic_mac.strip().lower()},
                    "addresses": [ip_value],
                    "routes": [{"to": "0.0.0.0/0" if "." in ip_value else "::/0", "via": gateway_value}],
                }
            },
        }
        if dns_values:
            network["ethernets"]["nic0"]["nameservers"] = {"addresses": dns_values}
        files["network-config"] = _yaml_dump(network)
    return files


def _yaml_scalar(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    return json.dumps(text, ensure_ascii=False)


def _yaml_dump(value: object, indent: int = 0) -> str:
    pad = " " * indent
    lines: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, (dict, list)):
                lines.append(f"{pad}{key}:")
                lines.append(_yaml_dump(item, indent + 2).rstrip("\n"))
            else:
                lines.append(f"{pad}{key}: {_yaml_scalar(item)}")
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, (dict, list)):
                lines.append(f"{pad}-")
                lines.append(_yaml_dump(item, indent + 2).rstrip("\n"))
            else:
                lines.append(f"{pad}- {_yaml_scalar(item)}")
    else:
        lines.append(f"{pad}{_yaml_scalar(value)}")
    return "\n".join(lines) + "\n"


def hash_password(password: str) -> str:
    """Use crypt(3) SHA-512 without placing the password in argv."""
    if "\n" in password or "\r" in password or "\0" in password:
        raise ProfileValidationError("Newlines and NUL are not supported in passwords.")
    try:
        proc = subprocess.run(["openssl", "passwd", "-6", "-stdin"], input=password+"\n", text=True, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ProfileValidationError("openssl passwd -6 is required to hash passwords.") from exc
    result = proc.stdout.strip()
    if not result.startswith("$6$"):
        raise ProfileValidationError("Unable to generate a SHA-512 crypt password hash.")
    return result


def build_windows_autounattend(*, language: str = "en-US", timezone: str = "Korea Standard Time", accept_eula: bool = False) -> str:
    """A partial Windows Setup answer; OS installation and logon remain interactive."""
    if not accept_eula:
        raise ProfileValidationError("Explicitly accept Microsoft Windows license terms first.")
    if not re.fullmatch(r"[A-Za-z0-9-]{1,20}", language):
        raise ProfileValidationError("Invalid Windows locale.")
    if not re.fullmatch(r"[A-Za-z0-9 _+-]{1,80}", timezone):
        raise ProfileValidationError("Invalid Windows timezone.")
    ns = "urn:schemas-microsoft-com:unattend"
    ET.register_namespace("", ns)
    root = ET.Element(f"{{{ns}}}unattend")
    settings = ET.SubElement(root, f"{{{ns}}}settings", {"pass": "oobeSystem"})
    attrs = {"name": "Microsoft-Windows-Shell-Setup", "processorArchitecture": "amd64", "publicKeyToken": "31bf3856ad364e35", "language": "neutral", "versionScope": "nonSxS"}
    shell = ET.SubElement(settings, f"{{{ns}}}component", attrs)
    ET.SubElement(shell, f"{{{ns}}}TimeZone").text = timezone
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def configure_vbr_answer_file(template_path: Path, output_path: Path, *, accept_licenses: bool = False) -> Path:
    if not accept_licenses:
        raise ProfileValidationError("Explicit acceptance of all Veeam license agreements is required before generating the answer file.")
    root = parse_answer_xml(read_answer_xml(template_path))
    if root.tag != "unattendedInstallationConfiguration":
        raise ProfileValidationError("Unexpected Veeam answer-file template root element.")
    if root.attrib.get("bundle", "").lower() != "vbr":
        raise ProfileValidationError("Selected answer-file template is not a VBR template.")
    if root.attrib.get("mode", "").lower() != "install" or root.attrib.get("version") != "1.0":
        raise ProfileValidationError("Expected a VBR install template with schema version 1.0.")
    properties = root.find("properties")
    if properties is None:
        raise ProfileValidationError("Veeam answer-file template does not contain a properties element.")

    forced = {
        "ACCEPT_EULA": "1",
        "ACCEPT_LICENSING_POLICY": "1",
        "ACCEPT_THIRDPARTY_LICENSES": "1",
        "ACCEPT_REQUIRED_SOFTWARE": "1",
        "VBR_SQLSERVER_INSTALL": "1",
        "VBR_SQLSERVER_ENGINE": "1",  # PostgreSQL only; MSSQL is deliberately excluded.
    }
    # Rebuild only the verified structure. Do not copy template comments,
    # optional placeholders or credentials into the response media.
    clean = ET.Element("unattendedInstallationConfiguration", {
        "bundle": "Vbr", "mode": "install", "version": root.attrib.get("version", "1.0")
    })
    properties = ET.SubElement(clean, "properties")
    for name, value in forced.items():
        ET.SubElement(properties, "property", {"name": name, "value": value})

    output_path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(clean).write(output_path, encoding="utf-8", xml_declaration=True)
    return output_path
