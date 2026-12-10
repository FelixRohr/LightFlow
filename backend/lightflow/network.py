"""Network interface listing. The interface is always selected by the user."""
from __future__ import annotations

import ipaddress
import socket

import psutil


def list_interfaces() -> list[dict]:
    stats = psutil.net_if_stats()
    out = []
    for name, addrs in psutil.net_if_addrs().items():
        ip = mac = mask = None
        for a in addrs:
            if a.family == socket.AF_INET and ip is None:
                ip, mask = a.address, a.netmask
            elif a.family == getattr(psutil, "AF_LINK", -1):
                mac = a.address
        if ip is None:
            continue
        broadcast = None
        if mask:
            try:
                broadcast = str(ipaddress.ip_network(f"{ip}/{mask}", strict=False).broadcast_address)
            except ValueError:
                pass
        out.append(
            {
                "name": name,
                "ip": ip,
                "mac": mac,
                "netmask": mask,
                "broadcast": broadcast,
                "up": bool(stats[name].isup) if name in stats else True,
                "loopback": ip.startswith("127."),
            }
        )
    return sorted(out, key=lambda i: i["name"])


def find_interface(name: str | None) -> dict | None:
    if not name:
        return None
    return next((i for i in list_interfaces() if i["name"] == name), None)
