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
