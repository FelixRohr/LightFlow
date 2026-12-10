"""Background device discovery (WLED mDNS, Art-Net poll, DDP query, sACN sources).

Runs only on the interface the user selected. Results are suggestions; adding
them as devices stays an explicit user action.
"""
from __future__ import annotations

import asyncio
import json
import logging
import socket
import struct
import time

import httpx

log = logging.getLogger("lightflow.discovery")

ARTPOLL = b"Art-Net\0" + struct.pack("<H", 0x2000) + struct.pack(">H", 14) + bytes([0x06, 0x00])
DDP_QUERY = struct.pack(">BBBBIH", 0x41, 0, 0, 251, 0, 0)  # query status/config


class _Proto(asyncio.DatagramProtocol):
    def __init__(self, handler):
        self.handler = handler

    def datagram_received(self, data, addr):
        try:
            self.handler(data, addr)
        except Exception:
            log.debug("bad datagram from %s", addr, exc_info=True)


class Discovery:
    def __init__(self) -> None:
        self.found: dict[str, dict] = {}
        self.tasks: list[asyncio.Task] = []
        self.transports: list[asyncio.DatagramTransport] = []
        self.iface: dict | None = None
        self.azc = None
        self.scanning = False

    def _add(self, protocol: str, ip: str, name: str, controller_type="generic", pixel_count=0, **extra) -> None:
        key = f"{protocol}:{ip}"
        entry = self.found.setdefault(key, {"protocol": protocol, "ip": ip})
        entry.update(name=name or ip, controller_type=controller_type, last_seen=time.time(), **extra)
        if pixel_count:
            entry["pixel_count"] = pixel_count

    async def start(self, iface: dict | None) -> None:
        await self.stop()
        self.iface = iface
        if not iface:
            return
        self.scanning = True
        loop = asyncio.get_running_loop()
        ip = iface["ip"]
        self.tasks.append(loop.create_task(self._wled_mdns(ip)))
        self.tasks.append(loop.create_task(self._poll_loop(loop, iface)))
        await self._listen_sacn(loop, ip)

    async def stop(self) -> None:
        self.scanning = False
        for t in self.tasks:
            t.cancel()
        self.tasks.clear()
        for tr in self.transports:
            tr.close()
        self.transports.clear()
        if self.azc is not None:
            try:
                await self.azc.async_close()
            except Exception:
                pass
            self.azc = None

    async def rescan(self) -> None:
        if self.iface:
            await self.start(self.iface)

    async def _wled_mdns(self, ip: str) -> None:
        try:
            from zeroconf import ServiceStateChange
            from zeroconf.asyncio import AsyncServiceBrowser, AsyncZeroconf

            self.azc = AsyncZeroconf(interfaces=[ip])

            def on_change(zeroconf, service_type, name, state_change):
                if state_change is ServiceStateChange.Added:
                    asyncio.ensure_future(self._wled_resolve(service_type, name))

            self._browser = AsyncServiceBrowser(self.azc.zeroconf, "_wled._tcp.local.", handlers=[on_change])
        except Exception as exc:
            log.warning("mDNS discovery unavailable: %s", exc)

    async def _wled_resolve(self, stype: str, name: str) -> None:
        info = await self.azc.async_get_service_info(stype, name, 2000)
        if not info:
            return
        for addr in info.parsed_addresses():
            if ":" in addr:
                continue
            await self.probe_wled(addr, name.split(".")[0])

    async def probe_wled(self, ip: str, fallback: str = "") -> None:
        try:
            async with httpx.AsyncClient(timeout=2) as c:
                info = (await c.get(f"http://{ip}/json/info")).json()
            self._add("wled", ip, info.get("name") or fallback, "wled", info.get("leds", {}).get("count", 0), mac=info.get("mac"))
        except Exception:
            self._add("wled", ip, fallback, "wled")

    async def _poll_loop(self, loop, iface: dict) -> None:
        ip, bcast = iface["ip"], iface.get("broadcast") or "255.255.255.255"
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.bind((ip, 6454))
            tr, _ = await loop.create_datagram_endpoint(lambda: _Proto(self._on_artnet), sock=sock)
            self.transports.append(tr)
            sock2 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock2.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock2.bind((ip, 0))
            tr2, _ = await loop.create_datagram_endpoint(lambda: _Proto(self._on_ddp), sock=sock2)
            self.transports.append(tr2)
        except OSError as exc:
            log.warning("discovery sockets unavailable: %s", exc)
            return
        while True:
            tr.sendto(ARTPOLL, (bcast, 6454))
            tr2.sendto(DDP_QUERY, (bcast, 4048))
            await asyncio.sleep(5)

    def _on_artnet(self, data: bytes, addr) -> None:
        if len(data) < 108 or data[:8] != b"Art-Net\0" or struct.unpack("<H", data[8:10])[0] != 0x2100:
            return
        ip = ".".join(str(b) for b in data[10:14]) or addr[0]
        name = data[26:44].split(b"\0")[0].decode("ascii", "ignore")
        self._add("artnet", ip, name, "artnet node")
        if "wled" in name.lower():
            asyncio.ensure_future(self.probe_wled(ip, name))

    def _on_ddp(self, data: bytes, addr) -> None:
        if len(data) < 10 or data[0] & 0xC0 != 0x40 or data[3] not in (250, 251, 252):
            return
        name = addr[0]
        try:
            name = json.loads(data[10:].decode()).get("name", name)
        except Exception:
            pass
        self._add("ddp", addr[0], name, "ddp device")

    async def _listen_sacn(self, loop, ip: str) -> None:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("", 5568))
            mreq = socket.inet_aton("239.255.250.214") + socket.inet_aton(ip)  # sACN discovery universe 64214
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
            tr, _ = await loop.create_datagram_endpoint(lambda: _Proto(self._on_sacn), sock=sock)
            self.transports.append(tr)
        except OSError as exc:
            log.warning("sACN discovery unavailable: %s", exc)

    def _on_sacn(self, data: bytes, addr) -> None:
        if len(data) < 108 or data[4:16] != b"ASC-E1.17\0\0\0":
            return
        name = data[44:108].split(b"\0")[0].decode("utf-8", "ignore")
        self._add("sacn", addr[0], name, "sacn source")

    def results(self) -> list[dict]:
        return sorted(self.found.values(), key=lambda d: (d["protocol"], d["ip"]))
