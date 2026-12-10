"""Colour layers: map (phase p, intensity v) to RGB floats 0..1."""
from __future__ import annotations

import numpy as np

from .base import Ctx, Layer, param, register


def hsv(h: np.ndarray, s: float = 1.0, v: float = 1.0) -> np.ndarray:
    h6 = (h % 1.0) * 6
    k = np.stack([(5 + h6) % 6, (3 + h6) % 6, (1 + h6) % 6], axis=1)
    return v - v * s * np.clip(np.minimum(k, 4 - k), 0, 1)


def palette(x: np.ndarray, stops: list[tuple[float, float, float]], cyclic: bool = False) -> np.ndarray:
    pts = np.array(stops + ([stops[0]] if cyclic else []), dtype=float)
    xs = np.linspace(0, 1, len(pts))
    x = x % 1.0 if cyclic else np.clip(x, 0, 1)
    return np.stack([np.interp(x, xs, pts[:, c]) for c in range(3)], axis=1)


def _tri(x: np.ndarray) -> np.ndarray:
    return 1 - np.abs(2 * (x % 1.0) - 1)


@register("color", "rainbow", "Rainbow", {"repeat": param(1.0, 0.25, 4, "Repeat")})
class Rainbow(Layer):
    def render(self, p, v, ctx: Ctx):
        return hsv(p * self.p["repeat"]) * v[:, None]


@register("color", "warm_white", "Warm White")
class WarmWhite(Layer):
    def render(self, p, v, ctx: Ctx):
        return np.array([1.0, 0.62, 0.25]) * v[:, None]


FIRE = [(0, 0, 0), (0.5, 0, 0), (1, 0.25, 0), (1, 0.7, 0), (1, 1, 0.7)]


@register("color", "fire", "Fire")
class FireColor(Layer):
    def render(self, p, v, ctx: Ctx):
        return palette(v, FIRE)


@register("color", "club_blue", "Club Blue")
class ClubBlue(Layer):
    def render(self, p, v, ctx: Ctx):
        c = palette(_tri(p), [(0, 0.05, 1), (0, 0.6, 1), (0.4, 0, 1)])
        return c * v[:, None]


@register("color", "uv", "UV")
class UV(Layer):
    def render(self, p, v, ctx: Ctx):
        return np.array([0.45, 0.0, 1.0]) * v[:, None]


@register("color", "festival", "Festival")
class Festival(Layer):
    def render(self, p, v, ctx: Ctx):
        c = palette(p, [(1, 0, 0.6), (1, 0.5, 0), (1, 0.9, 0), (0, 0.9, 1), (0.5, 0, 1)], cyclic=True)
        return c * v[:, None]


@register("color", "white", "White")
class White(Layer):
    def render(self, p, v, ctx: Ctx):
        return np.repeat(v[:, None], 3, axis=1)


@register("color", "custom", "Custom (scene colours)")
class Custom(Layer):
    def render(self, p, v, ctx: Ctx):
        a = np.array(ctx.colors[0] if ctx.colors else (1, 1, 1))
        b = np.array(ctx.colors[1] if len(ctx.colors) > 1 else a)
        return (a + (b - a) * _tri(p)[:, None]) * v[:, None]


def _lin(p: np.ndarray, a, b) -> np.ndarray:
    return np.array(a) + (np.array(b) - np.array(a)) * np.clip(p, 0, 1)[:, None]


@register("color", "gradient", "Gradient (scene colours)")
class Gradient(Layer):
    def render(self, p, v, ctx: Ctx):
        a = ctx.colors[0] if ctx.colors else (0, 1, 0)
        b = ctx.colors[1] if len(ctx.colors) > 1 else (1, 0, 0)
        return _lin(p, a, b) * v[:, None]


@register("color", "mono", "Mono (scene colour 1)")
class Mono(Layer):
    def render(self, p, v, ctx: Ctx):
        return np.array(ctx.colors[0] if ctx.colors else (1, 1, 1)) * v[:, None]


@register("color", "ocean", "Ocean")
class Ocean(Layer):
    def render(self, p, v, ctx: Ctx):
        return palette(_tri(p), [(0, 0.05, 0.4), (0, 0.5, 0.9), (0, 0.9, 0.8), (0.8, 1, 1)]) * v[:, None]


@register("color", "aurora", "Aurora")
class Aurora(Layer):
    def render(self, p, v, ctx: Ctx):
        return palette(p, [(0, 1, 0.35), (0, 0.7, 1), (0.55, 0.1, 1)], cyclic=True) * v[:, None]


@register("color", "sunset", "Sunset")
class Sunset(Layer):
    def render(self, p, v, ctx: Ctx):
        return palette(_tri(p), [(1, 0.1, 0), (1, 0.35, 0.1), (0.9, 0.1, 0.5), (0.3, 0, 0.5)]) * v[:, None]


@register("color", "ice", "Ice")
class Ice(Layer):
    def render(self, p, v, ctx: Ctx):
        return palette(_tri(p), [(0.7, 0.9, 1), (0.2, 0.6, 1), (1, 1, 1)]) * v[:, None]


@register("color", "neon", "Neon")
class Neon(Layer):
    def render(self, p, v, ctx: Ctx):
        return palette(p, [(1, 0, 0.6), (0, 1, 1), (0.6, 0, 1)], cyclic=True) * v[:, None]


@register("color", "candy", "Candy")
class Candy(Layer):
    def render(self, p, v, ctx: Ctx):
        return palette(p, [(1, 0.4, 0.7), (0.4, 0.9, 1), (1, 1, 0.5), (0.7, 0.5, 1)], cyclic=True) * v[:, None]


@register("color", "red_blue", "Red / Blue")
class RedBlue(Layer):
    def render(self, p, v, ctx: Ctx):
        c = np.where((p % 1.0 < 0.5)[:, None], np.array([1.0, 0, 0]), np.array([0, 0.2, 1.0]))
        return c * v[:, None]


@register("color", "beat_rainbow", "Beat Rainbow", {"jump": param(0.12, 0.02, 0.5, "Farbsprung pro Beat")})
class BeatRainbow(Layer):
    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.target = self.cur = 0.0

    def render(self, p, v, ctx: Ctx):
        if ctx.audio.get("beat"):
            self.target += self.p["jump"]
        self.cur += (self.target - self.cur) * min(1.0, ctx.dt * 10)
        return hsv(p * 0.5 + self.cur) * v[:, None]
