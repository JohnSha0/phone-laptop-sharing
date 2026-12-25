#!/bin/bash
set -euo pipefail
if (( EUID != 0 )); then
    echo "Run this installer with sudo." >&2
    exit 1
fi
source_dir="$(cd -- "$(dirname -- "$0")" && pwd)"
install -d -m 755 -o root -g root /usr/local/lib/phone-laptop-sharing /usr/local/libexec
install -m 644 -o root -g root "$source_dir/common.py" /usr/local/lib/phone-laptop-sharing/common.py
install -m 755 -o root -g root "$source_dir/helper.py" /usr/local/libexec/phone-laptop-sharing-helper
echo "Phone & Laptop Sharing system component installed. No service was enabled at boot."
