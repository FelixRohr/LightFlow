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


# ---------------------------------------------------------------- audio reactive / wandering

def _height(ctx: Ctx) -> np.ndarray:
    """Normalised height; falls back to path progress if everything sits at one height."""
    z = ctx.pos[:, 2]
    return z if np.ptp(z) > 1e-6 else ctx.t


def _idle(layer: Layer, ctx: Ctx, every: float) -> bool:
    """Spawn trigger without audio so effects keep moving."""
    last = getattr(layer, "_last_spawn", -1e9)
    if ctx.audio.get("level", 0.0) < 0.02 and ctx.clock - last > every:
        layer._last_spawn = ctx.clock
        return True
    return False


@register("motion", "sound_flow", "Sound Flow", {"rate": param(0.5, 0.05, 2, "Wandergeschwindigkeit"), "gain": param(1.3, 0.3, 3, "Empfindlichkeit"), "mirror": param(False, 0, 1, "Von der Mitte")})
class SoundFlow(Layer):
    """Loudness history travels along the path: the music 'wanders' through the LEDs."""

    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.h, self.c, self.acc = np.zeros(n), np.zeros(n), 0.0

    def render(self, ctx: Ctx):
        a = ctx.audio
        level = min(1.0, max(a.get("energy", 0.0) * 0.7, a.get("kick_env", 0.0), a.get("beat_env", 0.0) * 0.8) * self.p["gain"])
        self.acc += ctx.dt * self.p["rate"] * ctx.n
        k = min(int(self.acc), ctx.n)
        self.acc -= int(self.acc)
        hue = (ctx.time * 0.15) % 1.0
        if k > 0:
            self.h, self.c = np.roll(self.h, k), np.roll(self.c, k)
            self.h[:k], self.c[:k] = level, hue
        else:
            self.h[0], self.c[0] = max(self.h[0], level), hue
        if self.p["mirror"]:
            idx = np.abs(np.arange(ctx.n) * 2 - (ctx.n - 1)) // 2
            return self.h[idx], self.c[idx]
        return self.h.copy(), self.c.copy()


@register("motion", "beat_chase", "Beat Chase", {"heads": param(2, 1, 8, "Köpfe"), "tail": param(0.2, 0.02, 1, "Schweif"), "step": param(0.25, 0.05, 1, "Schritt pro Beat")})
class BeatChase(Layer):
    """Light head jumps one step forward on every beat."""

    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.target = self.pos = 0.0

    def render(self, ctx: Ctx):
        if ctx.audio.get("beat"):
            self.target += self.p["step"]
        elif ctx.audio.get("level", 0.0) < 0.02:
            self.target += ctx.dt * 0.4  # idle drift
        self.pos += (self.target - self.pos) * min(1.0, ctx.dt * 14)
        heads = max(1, int(self.p["heads"]))
        behind = (self.pos % 1.0 - (ctx.t * heads) % 1.0) % 1.0
        return np.exp(-behind / max(self.p["tail"], 1e-3) * 3), _flow(ctx)


@register("motion", "spectrum", "Equalizer", {"gain": param(1.4, 0.4, 3, "Gain"), "mirror": param(False, 0, 1, "Gespiegelt")})
class Spectrum(Layer):
    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.s = np.zeros(n)

    def render(self, ctx: Ctx):
        spec = np.array(ctx.audio.get("spectrum") or [0.0] * 32, dtype=float)
        x = 1 - np.abs(2 * ctx.t - 1) if self.p["mirror"] else ctx.t
        v = np.clip(np.interp(x, np.linspace(0, 1, len(spec)), spec) * self.p["gain"], 0, 1)
        self.s = np.maximum(v, self.s * np.exp(-ctx.dt * 7))
        return self.s.copy(), ctx.t


@register("motion", "vu_meter", "VU Meter", {"gain": param(1.3, 0.4, 3, "Gain")})
class VuMeter(Layer):
    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.lvl = self.peak = 0.0

    def render(self, ctx: Ctx):
        a = ctx.audio
        target = min(1.0, max(a.get("level", 0.0) * 0.7, a.get("energy", 0.0)) * self.p["gain"])
        self.lvl += (target - self.lvl) * (1 - np.exp(-ctx.dt * (30 if target > self.lvl else 8)))
        self.peak = max(self.lvl, self.peak - ctx.dt * 0.35)
        v = (ctx.t <= self.lvl).astype(float)
        v[np.abs(ctx.t - self.peak) <= 1.5 / max(ctx.n, 1)] = 1.0
        return v, ctx.t


@register("motion", "ripple", "Kick Ripple", {"speed": param(0.9, 0.2, 3, "Tempo"), "width": param(0.12, 0.03, 0.5, "Breite"), "center": param(False, 0, 1, "Von der Mitte")})
class Ripple(Layer):
    """Every kick sends a ring through 3D space starting at a random LED."""

    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.rings: list[list] = []

    def render(self, ctx: Ctx):
        a = ctx.audio
        if (a.get("kick") or a.get("beat") or _idle(self, ctx, 1.1)) and len(self.rings) < 8:
            origin = ctx.pos.mean(axis=0) if self.p["center"] else ctx.pos[self.rng.integers(ctx.n)]
            self.rings.append([0.0, origin])
        v = np.zeros(ctx.n)
        for ring in self.rings:
            ring[0] += ctx.dt * self.p["speed"]
            d = np.linalg.norm(ctx.pos - ring[1], axis=1)
            v = np.maximum(v, np.exp(-(((d - ring[0]) / self.p["width"]) ** 2)) * max(0.0, 1 - ring[0] / 1.6))
        self.rings = [r for r in self.rings if r[0] < 1.6]
        return v, (ctx.t * 0.5 + ctx.time * 0.3) % 1.0


@register("motion", "meteors", "Meteors", {"count": param(4, 1, 10, "Anzahl"), "tail": param(0.15, 0.03, 0.6, "Schweif")})
class Meteors(Layer):
    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.m: list[list[float]] = []

    def render(self, ctx: Ctx):
        a = ctx.audio
        if (a.get("beat") or _idle(self, ctx, 0.9)) and len(self.m) < int(self.p["count"]):
            self.m.append([-0.02, 0.5 + self.rng.random() * 0.7, self.rng.random()])
        boost = 0.5 + a.get("energy", 0.0) * 1.5
        tail = max(self.p["tail"], 1e-3)
        v, p = np.zeros(ctx.n), np.zeros(ctx.n)
        for m in self.m:
            m[0] += ctx.dt * m[1] * boost
            behind = m[0] - ctx.t
            val = np.where(behind >= 0, np.exp(-np.maximum(behind, 0) / tail * 4), 0.0)
            p = np.where(val > v, m[2], p)
            v = np.maximum(v, val)
        self.m = [m for m in self.m if m[0] - tail * 2 < 1.0]
        return v, p


@register("motion", "sweep3d", "Raum-Sweep", {"axis": param(2, 0, 2, "Achse (0=X 1=Y 2=Höhe)"), "width": param(0.15, 0.03, 0.6, "Breite")})
class Sweep3D(Layer):
    """A plane moves through the room - ideal for mixed upright / ceiling strips."""

    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.ph = 0.0

    def render(self, ctx: Ctx):
        c = ctx.pos[:, int(round(self.p["axis"]))]
        if np.ptp(c) < 1e-6:
            c = ctx.t
        self.ph += ctx.dt * (0.6 + 2.5 * ctx.audio.get("kick_env", 0.0))
        w = self.p["width"] * (1 + 0.6 * ctx.audio.get("energy", 0.0))
        return np.exp(-(((c - _tri(self.ph)) / w) ** 2) * 2), c


@register("motion", "rain", "Rain", {"density": param(0.5, 0.05, 1, "Dichte"), "tail": param(0.25, 0.05, 0.8, "Schweif")})
class Rain(Layer):
    """Drops fall along the height axis (upright strips); kicks create bursts."""

    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.drops: list[list[float]] = []

    def render(self, ctx: Ctx):
        a = ctx.audio
        spawn = int(self.rng.random() < ctx.dt * self.p["density"] * 8) + (3 if a.get("kick") else 0)
        for _ in range(spawn):
            if len(self.drops) < 24:
                self.drops.append([self.rng.random(), 1.05, 0.5 + self.rng.random() * 0.6])
        c = _height(ctx)
        lane = (ctx.pos[:, 0] * 0.8 + ctx.pos[:, 1] * 0.5) % 1.0
        tail = max(self.p["tail"], 1e-3)
        v = np.zeros(ctx.n)
        for d in self.drops:
            d[1] -= ctx.dt * d[2] * (0.7 + a.get("energy", 0.0))
            dl = np.abs(lane - d[0])
            dl = np.minimum(dl, 1 - dl)
            dz = c - d[1]
            v = np.maximum(v, np.where((dz >= 0) & (dl < 0.18), np.exp(-np.maximum(dz, 0) / tail * 4), 0.0))
        self.drops = [d for d in self.drops if d[1] > -tail]
        return v, lane


@register("motion", "color_wipe", "Color Wipe", {"speed": param(1.5, 0.3, 6, "Tempo")})
class ColorWipe(Layer):
    """On each beat a new colour wipes through the path."""

    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.h0, self.h1, self.f, self.last = 0.0, 0.0, 1.0, -1e9

    def render(self, ctx: Ctx):
        if ctx.audio.get("beat") or ctx.clock - self.last > 2.5:
            self.last = ctx.clock
            self.h0, self.h1, self.f = self.h1, (self.h1 + 0.18 + self.rng.random() * 0.1) % 1.0, 0.0
        self.f = min(1.2, self.f + ctx.dt * self.p["speed"])
        return np.ones(ctx.n), np.where(ctx.t < self.f, self.h1, self.h0)


@register("motion", "police", "Police", {"rate": param(5, 2, 16, "Tempo")})
class Police(Layer):
    def render(self, ctx: Ctx):
        ph = (ctx.clock * self.p["rate"] / 3) % 2.0
        flash = ((ph % 1.0) * 3) % 1.0 < 0.5
        left = ctx.t < 0.5
        active = left if ph < 1 else ~left
        return (active & flash).astype(float), np.full(ctx.n, 0.0 if ph < 1 else 0.66)


@register("motion", "heartbeat", "Heartbeat", {"rate": param(1.1, 0.4, 3, "Puls Hz")})
class Heartbeat(Layer):
    def render(self, ctx: Ctx):
        ph = (ctx.clock * self.p["rate"]) % 1.0
        v = np.exp(-(((ph - 0.05) / 0.05) ** 2)) + 0.7 * np.exp(-(((ph - 0.28) / 0.06) ** 2))
        return np.full(ctx.n, min(1.0, v)), _flow(ctx)


@register("motion", "lightning", "Lightning")
class Lightning(Layer):
    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.f, self.c = 0.0, 0.5

    def render(self, ctx: Ctx):
        self.f *= np.exp(-ctx.dt * 9)
        if self.rng.random() < ctx.dt * 0.8 or (ctx.audio.get("kick") and self.rng.random() < 0.4):
            self.f, self.c = 1.0, self.rng.random()
        v = self.f * (0.6 + 0.4 * self.rng.random()) * np.exp(-np.abs(ctx.t - self.c) / 0.35)
        return v, np.full(ctx.n, 0.6)


@register("motion", "starfield", "Starfield")
class Starfield(Layer):
    def __init__(self, n, params=None):
        super().__init__(n, params)
        self.ph = self.rng.random(n) * 6.28
        self.fr = 0.3 + self.rng.random(n) * 1.5
        self.hue = self.rng.random(n)

    def render(self, ctx: Ctx):
        v = (0.5 + 0.5 * np.sin(self.ph + ctx.clock * self.fr)) ** 8
        return np.clip(v * (0.6 + 0.8 * ctx.audio.get("energy", 0.0)), 0, 1), self.hue


@register("motion", "breathe", "Breathe")
class Breathe(Layer):
    def render(self, ctx: Ctx):
        return np.full(ctx.n, 0.5 + 0.5 * np.sin(2 * np.pi * ctx.time * 0.4)), _flow(ctx)
