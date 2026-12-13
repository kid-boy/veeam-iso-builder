# Changelog

## 0.2.0 — 2026-12-13

- Linux CLI and loopback web UI; per-user settings and build history.
- Source catalog, file/directory providers, SHA-256, duplicate checks and JSON/CSV import/export. Users obtain ISO media themselves; no automatic downloads.
- xorriso-based VSA/VIA seed and Windows answer ISO generation; PostgreSQL-only VBR config.
- Experimental Ubuntu Server remastering with source checksum and El Torito checks.
- Automated synthetic integration tests and ISO structure checks, including a genuine Ubuntu Server 24.04.3 remaster. QEMU BIOS and UEFI Ubuntu GRUB boot checks; GitHub CI passed on Ubuntu 22.04/24.04 and Debian 12; no complete OS or Veeam installation tests.
