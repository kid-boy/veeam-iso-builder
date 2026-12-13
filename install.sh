#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ "${1:-}" == "--install-system" ]]; then
  if [[ $(id -u) -eq 0 ]]; then apt-get update && apt-get install -y python3 python3-venv openssl xorriso
  elif command -v sudo >/dev/null; then sudo apt-get update && sudo apt-get install -y python3 python3-venv openssl xorriso
  else echo 'Install python3, python3-venv, openssl and xorriso with your system administrator.' >&2; exit 1; fi
fi
if [[ -r /etc/os-release ]]; then
  . /etc/os-release
  echo "Host: ${PRETTY_NAME:-unknown}"
  case "${ID:-} ${VERSION_ID:-}" in
    "ubuntu 22.04"|"ubuntu 24.04"|"debian 12") ;;
    *) echo "Note: this host OS is outside the initial target list; compatibility is not guaranteed." ;;
  esac
fi
command -v python3 >/dev/null || { echo 'python3 is required.' >&2; exit 1; }
python3 -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10 or later is required"'
for tool in openssl xorriso; do command -v "$tool" >/dev/null || { echo "$tool is missing. Install it or run ./install.sh --install-system" >&2; exit 1; }; done
if [[ ! -x .venv/bin/python ]]; then python3 -m venv .venv || { echo 'Virtual environment creation failed. Install python3-venv.' >&2; exit 1; }; fi
XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"; export XDG_CONFIG_HOME
PYTHONPATH="$PWD/src" .venv/bin/python - <<'PY'
from veeam_iso_builder.state import defaults, save_settings, load_settings, config_dir
save_settings(load_settings() if (config_dir()/"settings.json").exists() else defaults())
print('Configuration and working directories are ready.')
PY
printf 'Installation complete. Run ./run.sh or ./run.sh --help\n'
