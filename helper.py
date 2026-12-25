#!/usr/bin/python3 -I
"""Root-owned sharing helper. Installed with its private copy of common.py."""
import sys
sys.path.insert(0, "/usr/local/lib/phone-laptop-sharing")
from common import *
import os
import fcntl
import time
from pathlib import Path

UNIT = "phone-laptop-sharing-ssh"
TAG = "phone-laptop-sharing-managed"
STATE = Path("/run/phone-laptop-sharing")
CONFIG = STATE / "sshd_config"

def cmd(*args):
    p = subprocess.run(args, text=True, capture_output=True, timeout=45)
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or p.stdout.strip() or "Command failed: " + args[0])
    return p.stdout.strip()

def rules():
    return cmd("ufw", "status", "numbered")

def cleanup():
    # Delete only rules carrying our unique comment, highest number first.
    import re
    lines = rules().splitlines()
    nums = []
    for line in lines:
        if "# " + TAG in line:
            m = re.match(r"^\[\s*(\d+)\]", line)
            if m:
                nums.append(int(m.group(1)))
    for n in sorted(nums, reverse=True):
        cmd("ufw", "--force", "delete", str(n))

def stop_unit():
    subprocess.run(["systemctl", "stop", UNIT + ".service"], capture_output=True, timeout=30)
    if subprocess.run(["systemctl", "is-active", "--quiet", UNIT + ".service"]).returncode == 0:
        raise RuntimeError("The sharing SSH service could not be stopped.")
    if CONFIG.exists():
        CONFIG.unlink()
    if (STATE / "mode").exists():
        (STATE / "mode").unlink()

def stop_tailscale():
    errors = []
    if subprocess.run(["systemctl", "is-active", "--quiet", "tailscaled.service"]).returncode == 0:
        try:
            cmd("tailscale", "down")
        except Exception as e:
            errors.append(str(e))
    try:
        cmd("systemctl", "stop", "tailscaled.service")
    except Exception as e:
        errors.append(str(e))
    if errors:
        raise RuntimeError("; ".join(errors))

def stop_all():
    errors = []
    for operation in (stop_unit, cleanup, stop_tailscale):
        try:
            operation()
        except Exception as e:
            errors.append(str(e))
    if errors:
        raise RuntimeError("Some shutdown steps failed: " + "; ".join(errors))

def start(mode, phone=None):

    if cmd("ufw", "status").splitlines()[0] != "Status: active":
        raise ValueError("UFW is inactive. Sharing was not started.")
    if mode == "hotspot":
        ssid, peer, local = wifi()
        if ssid != SSID:
            raise ValueError("Connect to the configured Galaxy hotspot first.")
        stop_tailscale()
        iface = WIFI
    elif mode == "lan":
        _, peer, local = lan_addresses(phone)
        stop_tailscale()
        iface = WIFI
    else:
        cmd("systemctl", "start", "tailscaled.service")
        cmd("tailscale", "up", "--timeout=25s")
        local, peer, iface = ts_ip(), PHONE_TS, "tailscale0"
    # Keep the standard SSH service and socket untouched. Our own service
    # listens only on the selected address and permits only the phone.
    stop_unit()
    cleanup()
    rule = ["ufw", "allow", "in", "on", iface, "proto", "tcp", "from", peer, "to", local, "port", "22"]
    # UFW may merge identical existing rules. Never overwrite their comments.
    existing = cmd("ufw", "show", "added")
    import shlex
    target = rule[1:]
    duplicate = False
    for line in existing.splitlines():
        try:
            parts = shlex.split(line)
        except ValueError:
            continue
        if parts[:1] == ["ufw"] and parts[1:1+len(target)] == target:
            duplicate = True
    if not duplicate:
        cmd(*rule, "comment", TAG)
    try:
        Path("/run/sshd").mkdir(mode=0o755, exist_ok=True)
        STATE.mkdir(mode=0o755, exist_ok=True)
        os.chmod(STATE, 0o755)
        CONFIG.write_text(f"""Port 22
ListenAddress {local}
UsePAM yes
PrintMotd no
PasswordAuthentication yes
KbdInteractiveAuthentication no
PermitRootLogin no
AllowUsers {USER}@{peer}
PubkeyAuthentication yes
DisableForwarding yes
PermitTTY no
ClientAliveInterval 30
ClientAliveCountMax 3
ForceCommand internal-sftp
Subsystem sftp internal-sftp
""")
        os.chmod(CONFIG, 0o600)
        cmd("/usr/sbin/sshd", "-t", "-f", str(CONFIG))
        cmd("systemd-run", "--collect", "--unit=" + UNIT, "--property=Type=exec",
            "/usr/sbin/sshd", "-D", "-e", "-f", str(CONFIG))
        if cmd("systemctl", "is-active", UNIT + ".service") != "active":
            raise RuntimeError("The sharing SSH service did not start.")
        mode_file = STATE / "mode"
        mode_file.write_text(mode + "\n")
        os.chmod(mode_file, 0o644)
    except Exception:
        stop_unit()
        cleanup()
        raise
    print(f"{mode}: {local}, phone {peer}")

def main():
    if os.geteuid() != 0:
        raise ValueError("Run through the authorization dialog.")
    if len(sys.argv) < 2 or sys.argv[1] not in ("hotspot", "lan", "internet", "stop", "status"):
        raise ValueError("Expected hotspot, lan, internet, stop or status.")
    mode = sys.argv[1]
    if (mode == "lan" and len(sys.argv) != 3) or (mode != "lan" and len(sys.argv) != 2):
        raise ValueError("Only LAN mode accepts a phone IP address.")
    if mode == "status":
        print(rules())
        return
    lock = open("/run/lock/phone-laptop-sharing.lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if mode == "stop":
        stop_all()
        print("Sharing stopped.")
    else:
        start(mode, sys.argv[2] if mode == "lan" else None)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
