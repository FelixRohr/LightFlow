"""Effect composition: Motion + Color + Audio + Overlay per scene target."""
from __future__ import annotations

import numpy as np

from ..models import Scene
from ..vps import VirtualPixelSpace
from . import audio, color, motion, overlay  # noqa: F401  (register layers)
from .base import REGISTRY, Ctx, catalog  # noqa: F401


def hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    if len(h) != 6:
        return (1.0, 1.0, 1.0)
    return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


def _make(kind: str, spec, n: int):
    cls = REGISTRY[kind].get(spec.type) or next(iter(REGISTRY[kind].values()))
    return cls(n, spec.params)


class TargetRuntime:
    def __init__(self, scene: Scene, idx: np.ndarray, vps: VirtualPixelSpace):
        n = len(idx)
        self.idx = idx
        self.scene = scene
        self.time = 0.0
        self.ctx = Ctx(
            n=n,
            t=np.linspace(0, 1, n) if n > 1 else np.zeros(n),
            pos=vps.normalized[idx],
            colors=[hex_to_rgb(c) for c in scene.colors],
        )
        e = scene.effect
        self.motion = _make("motion", e.motion, n)
        self.color = _make("color", e.color, n)
        self.audio = _make("audio", e.audio, n)
        self.overlays = [_make("overlay", o, n) for o in e.overlays]

    def render(self, features: dict, dt: float, clock: float) -> np.ndarray:
        ctx = self.ctx
        ctx.audio, ctx.dt, ctx.clock = features, dt, clock
        ctx.time = self.time
        v, p = self.motion.render(ctx)
        rgb = self.color.render(p, v, ctx)
        gain, speed_mul = self.audio.render(ctx)
        rgb = rgb * gain
        for o in self.overlays:
            rgb = o.render(rgb, ctx)
        self.time += dt * 0.5 * self.scene.speed * speed_mul
        return np.clip(np.nan_to_num(rgb), 0, 1) * self.scene.brightness


class SceneRuntime:
    def __init__(self, scene: Scene, vps: VirtualPixelSpace):
        self.scene = scene
        self.targets = [
            TargetRuntime(scene, idx, vps)
            for t in (scene.targets or [])
            if len(idx := vps.target_indices(t)) > 0
        ]

    def render(self, frame: np.ndarray, features: dict, dt: float, clock: float) -> None:
        """Render into frame (M,3 float) in place."""
        frame.fill(0)
        for tr in self.targets:
            frame[tr.idx] = tr.render(features, dt, clock)
