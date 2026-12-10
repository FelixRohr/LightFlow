"""Built-in quick presets."""
from __future__ import annotations

from .models import EffectSpec, LayerSpec, Scene


def L(type_: str, **params) -> LayerSpec:
    return LayerSpec(type=type_, params=params)


def _preset(pid: str, name: str, brightness: float, speed: float, motion, color, audio=None, overlays=None, colors=None) -> Scene:
    return Scene(
        id=pid,
        name=name,
        builtin=True,
        brightness=brightness,
        speed=speed,
        colors=colors or ["#ff00aa", "#00aaff"],
        effect=EffectSpec(motion=motion, color=color, audio=audio or L("none"), overlays=overlays or []),
    )


PRESETS: list[Scene] = [
    _preset("warmup", "Warmup", 0.5, 0.3, L("wave", cycles=0.5), L("warm_white")),
    _preset("lounge", "Lounge", 0.6, 0.4, L("plasma", scale=0.8), L("club_blue"), L("energy", floor=0.5)),
    _preset("party", "Party", 0.9, 1.0, L("wave", cycles=2, sharpness=2), L("rainbow"), L("beat_trigger", floor=0.35), [L("sparkle", density=0.3)]),
    _preset("peak", "Peak Time", 1.0, 1.5, L("chase", count=4, tail=0.3), L("festival"), L("bpm_sync", beats_per_cycle=2), [L("flash", amount=0.5), L("sparkle", density=0.4)]),
    _preset("festival", "Festival", 1.0, 1.2, L("plasma", scale=1.5), L("festival"), L("energy", floor=0.3), [L("glitter", density=0.2)]),
    _preset("strobe", "Strobe", 1.0, 1.0, L("solid"), L("white"), None, [L("strobe", rate=12, duty=0.3, white=True)]),
    _preset("black", "Black", 0.0, 1.0, L("solid"), L("custom"), colors=["#000000", "#000000"]),
]
