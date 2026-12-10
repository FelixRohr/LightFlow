"""Real-time engine: audio -> effects -> virtual pixels -> protocol outputs."""
from __future__ import annotations

import asyncio
import base64
import logging
import time
from pathlib import Path

import numpy as np

from . import outputs as out_mod
from .audio import AudioAnalyzer, AudioCapture, empty_features
from .discovery import Discovery
from .effects import SceneRuntime
from .models import Scene
from .network import find_interface
from .presets import PRESETS
from .store import Store
from .vps import VirtualPixelSpace

log = logging.getLogger("lightflow.engine")
# output channel i carries source component ORDER[order][i]
ORDER = {o: ["RGB".index(c) for c in o] for o in ("RGB", "RBG", "GRB", "GBR", "BRG", "BGR")}


class Engine:
    def __init__(self, store: Store, plugin_dir: Path | None = None):
        self.store = store
        if plugin_dir:
            out_mod.load_plugins(plugin_dir)
        self.capture = AudioCapture()
        self.analyzer = AudioAnalyzer()
        self.discovery = Discovery()
        self.features = empty_features()
        self.vps = VirtualPixelSpace([], [], [])
        self.runtime: SceneRuntime | None = None
        self.scene: Scene | None = None
        self.blackout = False
        self.outputs: dict[str, out_mod.Output] = {}
        self.plan: dict[tuple[str, str], dict] = {}
        self.frame = np.zeros((0, 3), dtype=np.uint8)
        self.fframe = np.zeros((0, 3))
        self.fps = 0.0
        self.clients: set = set()
        self.output_error: str | None = None
        self.tasks: list[asyncio.Task] = []
        self.rebuild()
        self.apply_settings(restart_discovery=False)
        active = store.settings.active_scene
        self.activate(active or next(p for p in PRESETS if p.id == "black"))

    # ----- configuration -------------------------------------------------
    def rebuild(self) -> None:
        s = self.store
        self.vps = VirtualPixelSpace(s.list("segments"), s.list("groups"), s.list("paths"))
        self.fframe = np.zeros((self.vps.total, 3))
        self.frame = np.zeros((self.vps.total, 3), dtype=np.uint8)
        devices = {d.id: d for d in s.list("devices")}
        plan: dict[tuple[str, str], dict] = {}
        for seg in self.vps.segments:
            dev = devices.get(seg.controller)
            if dev is None or not dev.ip:
                continue
            proto = seg.protocol or dev.protocol
            entry = plan.setdefault((dev.id, proto), {"ip": dev.ip, "size": 0, "segs": []})
            off = seg.universe * 512 + seg.start_channel - 1
            entry["segs"].append((self.vps.slots[seg.id], off, ORDER[seg.color_order]))
            entry["size"] = max(entry["size"], off + seg.pixel_count * 3)
        self.plan = plan
        if self.scene is not None:
            self.runtime = SceneRuntime(self.scene, self.vps)

    def apply_settings(self, restart_discovery: bool = True) -> None:
        st = self.store.settings
        for o in self.outputs.values():
            o.close()
        self.outputs.clear()
        self.output_error = None
        iface = find_interface(st.network_interface)
        if iface is None:
            self.output_error = "No network interface selected" if not st.network_interface else "Selected network interface not found"
        else:
            for name, cls in out_mod.OUTPUTS.items():
                try:
                    self.outputs[name] = cls(iface["ip"])
                except OSError as exc:
                    self.output_error = f"{name}: {exc}"
        if restart_discovery:
            asyncio.ensure_future(self.discovery.start(iface))
        # audio: only ever the device the user picked
        if st.audio_device and self.capture.device_id != st.audio_device:
            self.capture.start(st.audio_device)
        elif not st.audio_device:
            self.capture.stop()
            self.capture.device_id = None

    def activate(self, scene: Scene) -> None:
        self.scene = scene.model_copy(deep=True)
        self.runtime = SceneRuntime(self.scene, self.vps)
        self.blackout = False

    # ----- loop ------------------------------------------------------------
    def tick(self, now: float, dt: float) -> None:
        if self.capture.running:
            if self.capture.samplerate != self.analyzer.sr:
                self.analyzer.set_samplerate(self.capture.samplerate)
            self.analyzer.feed(self.capture.read_new())
            self.features = self.analyzer.analyze(now)
        else:
            self.features = empty_features()
        if self.runtime is not None and self.vps.total:
            self.runtime.render(self.fframe, self.features, dt, now)
            self.fframe *= self.store.settings.master_brightness
        else:
            self.fframe.fill(0)
        if self.blackout:
            self.fframe.fill(0)
        np.clip(self.fframe * 255 + 0.5, 0, 255, out=self.fframe)
        self.frame = self.fframe.astype(np.uint8)
        self.send()

    def build_buffers(self) -> dict[tuple[str, str], tuple[str, np.ndarray]]:
        bufs = {}
        for key, e in self.plan.items():
            buf = np.zeros(e["size"], dtype=np.uint8)
            for slot, off, perm in e["segs"]:
                rows = self.frame[slot.start : slot.start + slot.count]
                if slot.segment.direction == "reverse":
                    rows = rows[::-1]  # physical order
                buf[off : off + slot.count * 3] = rows[:, perm].ravel()
            bufs[key] = (e["ip"], buf)
        return bufs

    def send(self) -> None:
        if not self.outputs:
            return
        for (_dev, proto), (ip, buf) in self.build_buffers().items():
            out = self.outputs.get(proto)
            if out is None:
                continue
            try:
                out.send(ip, buf)
            except (BlockingIOError, InterruptedError):
                pass
            except OSError as exc:
                self.output_error = f"{proto} -> {ip}: {exc}"

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        last = time.monotonic()
        next_t = loop.time()
        n = 0
        fps_t = last
        while True:
            now = time.monotonic()
            dt = min(now - last, 0.25)
            last = now
            try:
                self.tick(now, dt)
                n += 1
                if n % 2 == 0:
                    await self.broadcast()
            except Exception:
                log.exception("tick failed")
            if now - fps_t >= 1.0:
                self.fps = n / (now - fps_t)
                n, fps_t = 0, now
            next_t += 1.0 / self.store.settings.fps
            delay = next_t - loop.time()
            if delay < -0.1:
                next_t = loop.time()
            await asyncio.sleep(max(0.0, delay))

    async def broadcast(self, message: dict | None = None) -> None:
        if not self.clients:
            return
        if message is None:
            message = {
                "type": "frame",
                "frame": base64.b64encode(self.frame.tobytes()).decode(),
                "audio": self.features,
                "fps": round(self.fps, 1),
                "scene": self.scene.id if self.scene else None,
                "blackout": self.blackout,
            }
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    # ----- background jobs ---------------------------------------------------
    async def start(self) -> None:
        loop = asyncio.get_running_loop()
        self.tasks = [loop.create_task(self.run()), loop.create_task(self._status_loop())]
        iface = find_interface(self.store.settings.network_interface)
        await self.discovery.start(iface)

    async def stop(self) -> None:
        for t in self.tasks:
            t.cancel()
        await self.discovery.stop()
        self.capture.stop()
        for o in self.outputs.values():
            o.close()

    async def _status_loop(self) -> None:
        while True:
            await asyncio.gather(*(self._ping(d) for d in self.store.list("devices")))
            await asyncio.sleep(10)

    async def _ping(self, dev) -> None:
        try:
            proc = await asyncio.create_subprocess_exec(
                "ping", "-c1", "-W1", dev.ip,
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            )
            dev.online = (await proc.wait()) == 0
        except Exception:
            dev.online = None
