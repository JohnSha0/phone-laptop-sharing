import ipaddress
import json
import subprocess

WIFI = "wlp6s0"
SSID = "Galaxy S23 FE C3D8"
PHONE_TS = "100.107.77.71"
USER = "jo"

def run(*args, timeout=12):
    return subprocess.run(args, text=True, capture_output=True, timeout=timeout, check=True).stdout.strip()

def wifi():
    uuid = run("nmcli", "-g", "GENERAL.CON-UUID", "device", "show", WIFI)
    if not uuid or uuid == "--":
        raise ValueError("Connect the laptop to Wi-Fi first.")
    ssid = run("nmcli", "-g", "802-11-wireless.ssid", "connection", "show", uuid)
    routes = json.loads(run("ip", "-j", "-4", "route", "show", "default", "dev", WIFI))
    routes = [r for r in routes if r.get("gateway")]
    if not routes:
        raise ValueError("No Wi-Fi gateway was found.")
    r = min(routes, key=lambda v: v.get("metric", 0))
    gateway = str(ipaddress.IPv4Address(r["gateway"]))
    addresses = json.loads(run("ip", "-j", "-4", "addr", "show", "dev", WIFI))
    candidates = [a for d in addresses for a in d.get("addr_info", []) if a.get("scope") == "global"]
    for a in candidates:
        net = ipaddress.IPv4Interface(f'{a["local"]}/{a["prefixlen"]}')
        if ipaddress.IPv4Address(gateway) in net.network:
            return ssid, gateway, str(net.ip)
    raise ValueError("No Wi-Fi address on the gateway subnet was found.")

def ts_ip():
    return str(ipaddress.IPv4Address(run("tailscale", "ip", "-4").splitlines()[0]))

def wifi_networks():
    """Return the connected SSID and IPv4 interfaces on the Wi-Fi device."""
    uuid = run("nmcli", "-g", "GENERAL.CON-UUID", "device", "show", WIFI)
    if not uuid or uuid == "--":
        raise ValueError("Connect the laptop to Wi-Fi first.")
    ssid = run("nmcli", "-g", "802-11-wireless.ssid", "connection", "show", uuid)
    addresses = json.loads(run("ip", "-j", "-4", "addr", "show", "dev", WIFI))
    nets = [ipaddress.IPv4Interface(f'{a["local"]}/{a["prefixlen"]}')
            for d in addresses for a in d.get("addr_info", []) if a.get("scope") == "global"]
    if not nets:
        raise ValueError("The Wi-Fi connection has no IPv4 address.")
    return ssid, nets

def lan_addresses(phone):
    peer = ipaddress.IPv4Address(phone)
    ssid, nets = wifi_networks()
    for net in nets:
        if (peer in net.network and peer != net.ip and
            peer != net.network.network_address and peer != net.network.broadcast_address):
            return ssid, str(peer), str(net.ip)
    raise ValueError("The phone address must be on the laptop's Wi-Fi subnet.")
