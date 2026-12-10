"""Audio layers: return a gain (0..1) and a speed multiplier for the motion layer."""
from __future__ import annotations

from .base import Ctx, Layer, param, register


def _mix(floor: float, env: float, sens: float) -> float:
    return min(1.0, floor + (1 - floor) * min(1.0, env * sens))


@register("audio", "none", "None")
class NoAudio(Layer):
    def render(self, ctx: Ctx):
        return 1.0, 1.0


@register("audio", "bass_trigger", "Bass Trigger", {"floor": param(0.2, 0, 1, "Idle level"), "sensitivity": param(1.0, 0.3, 3, "Sensitivity")})
class BassTrigger(Layer):
    def render(self, ctx: Ctx):
        return _mix(self.p["floor"], ctx.audio.get("kick_env", 0.0), self.p["sensitivity"]), 1.0


@register("audio", "beat_trigger", "Beat Trigger", {"floor": param(0.3, 0, 1, "Idle level"), "sensitivity": param(1.0, 0.3, 3, "Sensitivity")})
class BeatTrigger(Layer):
    def render(self, ctx: Ctx):
        return _mix(self.p["floor"], ctx.audio.get("beat_env", 0.0), self.p["sensitivity"]), 1.0


@register("audio", "bpm_sync", "BPM Sync", {"beats_per_cycle": param(2, 0.5, 16, "Beats per cycle")})
class BpmSync(Layer):
    def render(self, ctx: Ctx):
        bpm = ctx.audio.get("bpm") or 120.0
        # engine base rate is 0.5 cycles/s, so scale relative to that
        return 1.0, 2 * (bpm / 60.0) / max(self.p["beats_per_cycle"], 0.25)


@register("audio", "energy", "Energy Response", {"floor": param(0.25, 0, 1, "Idle level"), "sensitivity": param(1.0, 0.3, 3, "Sensitivity")})
class Energy(Layer):
    def render(self, ctx: Ctx):
        e = ctx.audio.get("energy", 0.0)
        return _mix(self.p["floor"], e, self.p["sensitivity"]), 0.7 + 0.8 * e


@register("audio", "beat_boost", "Beat Boost", {"boost": param(3.0, 0.5, 6, "Tempo-Schub"), "floor": param(0.55, 0, 1, "Idle level")})
class BeatBoost(Layer):
    """Motion surges forward on every beat."""

    def render(self, ctx: Ctx):
        env = ctx.audio.get("beat_env", 0.0)
        return self.p["floor"] + (1 - self.p["floor"]) * env, 1.0 + self.p["boost"] * env


@register("audio", "snare_trigger", "Snare Trigger", {"floor": param(0.3, 0, 1, "Idle level"), "sensitivity": param(1.0, 0.3, 3, "Sensitivity")})
class SnareTrigger(Layer):
    def render(self, ctx: Ctx):
        return _mix(self.p["floor"], ctx.audio.get("snare_env", 0.0), self.p["sensitivity"]), 1.0


BAND_KEYS = ["sub_bass", "low_mid", "mid", "high", "treble"]


@register("audio", "band_follow", "Band Follow", {"band": param(0, 0, 4, "Band (0=Sub … 4=Treble)"), "floor": param(0.2, 0, 1, "Idle level"), "sensitivity": param(1.2, 0.3, 3, "Sensitivity")})
class BandFollow(Layer):
    def render(self, ctx: Ctx):
        key = BAND_KEYS[min(4, max(0, int(round(self.p["band"]))))]
        return _mix(self.p["floor"], ctx.audio.get("bands", {}).get(key, 0.0), self.p["sensitivity"]), 1.0
