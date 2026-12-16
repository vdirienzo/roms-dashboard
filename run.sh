#!/bin/bash
# Launch the ROM dashboard from the console or a PC.
set -u
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APP_DIR" || exit 1
export HOME="${HOME:-/userdata/system}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/var/run}"
exec python3 "$APP_DIR/main.py" "$@"
