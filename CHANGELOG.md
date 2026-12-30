# Changelog

## 0.3.1 — 2026-12-30

- **Security:** the web access token is part of the address instead of a cookie. Browsers send `127.0.0.1` cookies to every port, so another local account's web server could capture and reuse the session.
- Ubuntu images with a static IPv4 address accept IPv6 DNS servers again (regression in 0.3.0).
- An ISO whose catalog entry could not be saved is no longer added by a later save in the same scan or import.

## 0.3.0 — 2026-12-30

### Security

- **Changed:** the web UI requires an access token printed at startup. Previously any local account on the host could open the UI and create or read files as the user running it.
- Settings, catalog, history and exported lists are created with mode `0600` from the start, and settings are replaced atomically.
- CSV export neutralizes spreadsheet formulas in file names and volume labels.
- Answer files with a DOCTYPE or over 4 MiB are rejected.
- CI actions are pinned to commit hashes, with monthly Dependabot updates.

### Added

- `--sha256` for `media add` and `media verify` to compare with a vendor-published checksum.
- `--timezone` and `--ntp` for appliances; `--timezone` and `--ssh-key` for Ubuntu. NTP is unverified on a real appliance.
- `history` command, failed builds in the history, and `--version`.
- Password confirmation in the web UI.

### Fixed

- Files that are not ISO images could be registered in the catalog.
- One damaged file no longer stops a directory scan or import. **Changed:** both exit with 2 when entries were skipped.
- An idle browser connection could block the whole web UI.
- Malformed XML, damaged catalogs and non-ASCII form tokens caused tracebacks or dropped connections.
- Network mistakes are rejected: a gateway outside the subnet, a network or broadcast address, and MAC, gateway or DNS without a static IP. VIA-only options with VSA were silently ignored.
- `media remove` reports paths that are not in the catalog.

## 0.2.0 — 2026-12-13

- Linux CLI and loopback web UI; per-user settings and build history.
- Source catalog, file/directory providers, SHA-256, duplicate checks and JSON/CSV import/export. Users obtain ISO media themselves; no automatic downloads.
- xorriso-based VSA/VIA seed and Windows answer ISO generation; PostgreSQL-only VBR config.
- Experimental Ubuntu Server remastering with source checksum and El Torito checks.
- Automated synthetic integration tests and ISO structure checks, including a genuine Ubuntu Server 24.04.3 remaster. QEMU BIOS and UEFI Ubuntu GRUB boot checks; GitHub CI passed on Ubuntu 22.04/24.04 and Debian 12; no complete OS or Veeam installation tests.
