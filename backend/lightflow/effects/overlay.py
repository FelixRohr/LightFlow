"""Overlay layers applied on top of the composed colour."""
from __future__ import annotations

import numpy as np

from .base import Ctx, Layer, param, register
from .color import hsv


@register("overlay", "sparkle", "Sparkle", {"density": param(0.3, 0.02, 1, "Density")})
class Sparkle(Layer):
    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.s = np.zeros(n)

    def render(self, rgb, ctx: Ctx):
        self.s *= np.exp(-ctx.dt * 7)
        hits = self.rng.random(ctx.n) < self.p["density"] * 0.04 * min(ctx.dt * 60, 3)
        self.s[hits] = 1.0
        return np.clip(rgb + self.s[:, None], 0, 1)


@register("overlay", "glitter", "Glitter", {"density": param(0.2, 0.02, 1, "Density")})
class Glitter(Layer):
    def render(self, rgb, ctx: Ctx):
        hits = self.rng.random(ctx.n) < self.p["density"] * 0.05
        if hits.any():
            rgb = rgb.copy()
            rgb[hits] = hsv(self.rng.random(int(hits.sum())))
        return rgb


@register("overlay", "flash", "Flash (on beat)", {"amount": param(0.6, 0.1, 1, "Amount")})
class Flash(Layer):
    def render(self, rgb, ctx: Ctx):
        k = ctx.audio.get("beat_env", 0.0) * self.p["amount"]
        return rgb + (1 - rgb) * k


@register("overlay", "strobe", "Strobe", {"rate": param(10, 1, 25, "Rate Hz"), "duty": param(0.3, 0.05, 0.9, "Duty"), "white": param(True, 0, 1, "White flash")})
class Strobe(Layer):
    def render(self, rgb, ctx: Ctx):
        on = (ctx.clock * self.p["rate"]) % 1.0 < self.p["duty"]
        if not on:
            return np.zeros_like(rgb)
        return np.ones_like(rgb) if self.p["white"] else rgb


@register("overlay", "beat_strobe", "Kick Strobe")
class BeatStrobe(Layer):
    def render(self, rgb, ctx: Ctx):
        return np.ones_like(rgb) if ctx.audio.get("kick_env", 0.0) > 0.75 else rgb


@register("overlay", "snare_flash", "Snare Flash", {"amount": param(0.7, 0.1, 1, "Amount")})
class SnareFlash(Layer):
    def render(self, rgb, ctx: Ctx):
        k = min(1.0, ctx.audio.get("snare_env", 0.0) * self.p["amount"])
        return rgb + (1 - rgb) * k
