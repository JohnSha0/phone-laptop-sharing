#!/bin/bash
set -euo pipefail
if (( EUID != 0 )); then
    echo "Run this uninstaller with sudo." >&2
    exit 1
fi
helper=/usr/local/libexec/phone-laptop-sharing-helper
if [[ -x "$helper" ]]; then
    "$helper" stop
fi
rm -f -- "$helper" /usr/local/lib/phone-laptop-sharing/common.py
rm -rf -- /usr/local/lib/phone-laptop-sharing/__pycache__
rmdir -- /usr/local/lib/phone-laptop-sharing 2>/dev/null || true
echo "System component removed."
