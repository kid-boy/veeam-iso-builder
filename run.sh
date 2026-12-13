#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
[[ -x .venv/bin/python ]] || { echo 'Run ./install.sh first.' >&2; exit 1; }
command -v xorriso >/dev/null || { echo 'xorriso is required.' >&2; exit 1; }
command -v openssl >/dev/null || { echo 'openssl is required.' >&2; exit 1; }
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
if [[ $# -eq 0 ]]; then set -- gui; fi
exec .venv/bin/python -m veeam_iso_builder "$@"
