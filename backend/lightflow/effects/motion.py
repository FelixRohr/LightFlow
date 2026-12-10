"""Motion layers: produce intensity (v) and a colour phase (p), both 0..1 per pixel."""
from __future__ import annotations

import numpy as np

from .base import Ctx, Layer, param, register


def _flow(ctx: Ctx) -> np.ndarray:
    return (ctx.t + ctx.time * 0.15) % 1.0


def _tri(x: float) -> float:
    x = x % 2.0
    return x if x <= 1 else 2 - x


@register("motion", "solid", "Solid")
class Solid(Layer):
    def render(self, ctx: Ctx):
        return np.ones(ctx.n), ctx.t


@register("motion", "wave", "Wave", {"cycles": param(1.0, 0.25, 8, "Cycles"), "sharpness": param(1.0, 1, 6, "Sharpness")})
class Wave(Layer):
    def render(self, ctx: Ctx):
        v = 0.5 + 0.5 * np.sin(2 * np.pi * (self.p["cycles"] * ctx.t - ctx.time))
        return v ** self.p["sharpness"], _flow(ctx)


@register("motion", "chase", "Chase", {"count": param(1, 1, 8, "Heads"), "tail": param(0.25, 0.02, 1, "Tail")})
class Chase(Layer):
    def render(self, ctx: Ctx):
        count = max(1, int(self.p["count"]))
        d = (ctx.t * count - ctx.time) % 1.0
        # distance behind the head, head at d == 0
        behind = (1.0 - d) % 1.0 * (1.0 / count)
        v = np.exp(-behind / max(self.p["tail"] / count, 1e-3) * 3)
        return v, _flow(ctx)


@register("motion", "wavelength", "Wavelength", {"pixels": param(30, 4, 300, "Pixels per wave")})
class Wavelength(Layer):
    def render(self, ctx: Ctx):
        i = np.arange(ctx.n)
        v = 0.5 + 0.5 * np.sin(2 * np.pi * (i / self.p["pixels"] - ctx.time * 2))
        return v, (i / self.p["pixels"]) % 1.0


@register("motion", "pulse", "Pulse", {"rate": param(2.0, 0.25, 8, "Rate"), "sharpness": param(2.0, 1, 8, "Sharpness")})
class Pulse(Layer):
    def render(self, ctx: Ctx):
        v = 0.5 + 0.5 * np.sin(2 * np.pi * ctx.time * self.p["rate"])
        return np.full(ctx.n, v ** self.p["sharpness"]), _flow(ctx)


@register("motion", "bounce", "Bounce", {"width": param(0.12, 0.02, 0.5, "Width")})
class Bounce(Layer):
    def render(self, ctx: Ctx):
        head = _tri(ctx.time * 2)
        v = np.exp(-np.abs(ctx.t - head) / max(self.p["width"], 1e-3) * 2)
        return v, _flow(ctx)


@register("motion", "scan", "Scan", {"width": param(0.1, 0.01, 0.5, "Width")})
class Scan(Layer):
    def render(self, ctx: Ctx):
        head = (ctx.time * 1.0) % 1.0
        half = self.p["width"] / 2
        edge = 1.0 / max(ctx.n, 1)
        v = np.clip((half - np.abs(ctx.t - head)) / edge + 0.5, 0, 1)
        return v, _flow(ctx)


@register("motion", "fire", "Fire", {"cooling": param(0.5, 0.05, 1, "Cooling"), "sparking": param(0.6, 0.05, 1, "Sparking")})
class Fire(Layer):
    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.heat = np.zeros(n)

    def render(self, ctx: Ctx):
        h = self.heat
        k = min(ctx.dt * 40, 3.0)
        h -= self.rng.random(ctx.n) * (self.p["cooling"] * 0.08 + 0.01) * k * (30 / max(ctx.n, 30) + 0.4)
        np.maximum(h, 0, out=h)
        if ctx.n > 2:
            h[2:] = (h[1:-1] + 2 * h[:-2]) / 3 * 0.5 + h[2:] * 0.5
        if self.rng.random() < self.p["sparking"] * min(k, 1.0):
            h[self.rng.integers(0, min(7, ctx.n))] += 0.6 + 0.4 * self.rng.random()
        np.clip(h, 0, 1, out=h)
        return h.copy(), h.copy()


@register("motion", "plasma", "Plasma", {"scale": param(1.0, 0.3, 4, "Scale")})
class Plasma(Layer):
    def render(self, ctx: Ctx):
        x, y, z = ctx.pos[:, 0], ctx.pos[:, 1], ctx.pos[:, 2]
        s, tm = self.p["scale"], ctx.time
        v = (
            np.sin(x * s * 6 + tm * 2)
            + np.sin(y * s * 5 + tm * 1.3)
            + np.sin((x + y + z) * s * 4 - tm)
            + np.sin(ctx.t * s * 7 + tm * 0.7)
        )
        v = (v + 4) / 8
        return v, v
