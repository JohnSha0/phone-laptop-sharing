#!/usr/bin/python3
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from common import *

HELPER = "/usr/local/libexec/phone-laptop-sharing-helper"
TITLE = "Phone & Laptop Sharing"

def dialog(*args):
    return subprocess.run(["zenity", *args, "--title=" + TITLE], text=True, capture_output=True)

def message(s, error=False):
    dialog("--error" if error else "--info", "--width=490", "--text=" + s)

def safe(f, fallback="Unavailable"):
    try:
        return f()
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return fallback

def active(unit):
    return subprocess.run(["systemctl", "is-active", "--quiet", unit],
                          capture_output=True).returncode == 0

def endpoint(host, port):
    try:
        with socket.create_connection((host, port), timeout=3):
            return True
    except OSError:
        return False

def current_wifi():
    return safe(wifi, None)

def show_status():
    w = current_wifi()
    ts = safe(ts_ip)
    running = active("phone-laptop-sharing-ssh.service")
    mode = "Off"
    if running:
        mode = safe(lambda: Path("/run/phone-laptop-sharing/mode").read_text().strip().title(), "Unknown")
    ftp_local = "Reachable" if w and w[0] == SSID and endpoint(w[1], 2121) else "Unavailable"
    ftp_ts = "Reachable" if ts != "Unavailable" and endpoint(PHONE_TS, 2121) else "Unavailable"
    fw = safe(lambda: next(l.strip().split("=",1)[1] for l in Path("/etc/ufw/ufw.conf").read_text().splitlines() if l.startswith("ENABLED=")))
    firewall_detail = "Live firewall status unavailable"
    if Path(HELPER).exists():
        p = subprocess.run(["pkexec", HELPER, "status"], capture_output=True, text=True)
        if p.returncode == 0:
            lines = p.stdout.splitlines()
            firewall_detail = lines[0] if lines else "Unknown"
            firewall_detail += f" · Sharing rules: {sum('phone-laptop-sharing-managed' in line for line in lines)}"
    message(f"Mode: {mode}\nWi-Fi: {w[0] if w else 'Unavailable'}\n"
            f"Local laptop: {w[2] if w else 'Unavailable'}\nGateway: {w[1] if w else 'Unavailable'}\n"
            f"Tailscale laptop: {ts}\nTailscale service: {'Running' if active('tailscaled.service') else 'Stopped'}\nSharing SSH: {'Running' if running else 'Stopped'}\n"
            f"Standard SSH: {'Running' if active('ssh.service') or active('ssh.socket') else 'Stopped'}\n"
            f"UFW configured enabled: {fw}\nUFW live: {firewall_detail}\nPhone FTP on hotspot: {ftp_local}\nPhone FTP on internet: {ftp_ts}")

def copy_address(addr):
    if shutil.which("xclip"):
        subprocess.run(["xclip", "-selection", "clipboard"], input=addr, text=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        message("Clipboard tool unavailable. Address: " + addr)

def action(mode):
    if not Path(HELPER).exists():
        message("The system component needs installation. Run the provided install-system.sh once with sudo.", True)
        return
    if mode == "hotspot":
        w = current_wifi()
        if not w or w[0] != SSID:
            message("Connect to the Galaxy S23 FE C3D8 hotspot first.", True)
            return
    extra = []
    lan = None
    if mode == "lan":
        w = safe(wifi_networks, None)
        if not w:
            message("Connect the laptop to the same trusted Wi-Fi as your phone first.", True)
            return
        r = dialog("--entry", "--width=500",
                   "--text=Enter your phone's local Wi-Fi IP address (shown by Material Files FTP Server).")
        if r.returncode or not r.stdout.strip():
            return
        lan = safe(lambda: lan_addresses(r.stdout.strip()), None)
        if not lan:
            message("Enter a valid phone IP on the same Wi-Fi subnet as the laptop.", True)
            return
        extra = [lan[1]]
    p = subprocess.run(["pkexec", HELPER, mode, *extra], capture_output=True, text=True)
    if p.returncode:
        message(p.stderr.strip() or "Authorization was cancelled or sharing could not start.", True)
        return
    if mode == "stop":
        message("Sharing stopped and the laptop Tailscale service is off. Stop the Material Files FTP server on your phone too.")
        return
    if mode == "hotspot":
        w = current_wifi()
        if not w:
            message("The hotspot connection was lost.", True)
            return
        _, peer, local = w
    elif mode == "lan":
        _, peer, local = lan
    else:
        local, peer = safe(ts_ip, ""), PHONE_TS
        if not local:
            message("Tailscale has no laptop address.", True)
            return
    url = f"ftp://{peer}:2121/"
    ftp_ok = endpoint(peer, 2121)
    if ftp_ok:
        subprocess.Popen(["thunar", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    route = ""
    if mode == "internet":
        def ping_route():
            p = subprocess.run(["tailscale", "ping", "--c", "1", "--timeout", "4s", PHONE_TS],
                               capture_output=True, text=True, timeout=8)
            return (p.stdout + p.stderr).strip()
        route = "\nTailscale: " + safe(ping_route, "Unknown")
    addr = f"sftp://jo@{local}:22/home/jo"
    result = dialog("--question", "--width=520", "--ok-label=Copy address", "--cancel-label=Close",
                    "--text=" + f"{mode.title()} sharing is active.\nLaptop SFTP: {addr}\n"
                    f"Phone FTP: {'Opened in Thunar' if ftp_ok else 'Unavailable. Start the Material Files FTP server.'}"
                    + route)
    if result.returncode == 0:
        copy_address(addr)

def main():
    while True:
        r = dialog("--list", "--width=430", "--height=330", "--column=Sharing mode",
                   "Hotspot", "Local Wi-Fi", "Internet", "Stop sharing", "Status", "--ok-label=Select")
        if r.returncode or not r.stdout.strip():
            return
        selection = r.stdout.strip()
        if selection == "Status":
            show_status()
        else:
            action({"Hotspot":"hotspot", "Local Wi-Fi":"lan", "Internet":"internet", "Stop sharing":"stop"}[selection])
        return

if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        message(str(e), True)
