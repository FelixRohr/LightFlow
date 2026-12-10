"""Built-in presets: the 7 quick presets plus categorised console presets."""
from __future__ import annotations

from .models import EffectSpec, LayerSpec, Scene


def L(type_: str, **params) -> LayerSpec:
    return LayerSpec(type=type_, params=params)


def _preset(pid, name, category, brightness, speed, motion, color, audio=None, overlays=None, colors=None, desc="") -> Scene:
    return Scene(
        id=pid,
        name=name,
        builtin=True,
        category=category,
        description=desc,
        brightness=brightness,
        speed=speed,
        colors=colors or ["#ff00aa", "#00aaff"],
        effect=EffectSpec(motion=motion, color=color, audio=audio or L("none"), overlays=overlays or []),
    )


Q, S, A, P = "Quick", "Sound", "Ambient", "Party"

PRESETS: list[Scene] = [
    _preset("warmup", "Warmup", Q, 0.5, 0.3, L("wave", cycles=0.5), L("warm_white")),
    _preset("lounge", "Lounge", Q, 0.6, 0.4, L("plasma", scale=0.8), L("club_blue"), L("energy", floor=0.5)),
    _preset("party", "Party", Q, 0.9, 1.0, L("wave", cycles=2, sharpness=2), L("rainbow"), L("beat_trigger", floor=0.35), [L("sparkle", density=0.3)]),
    _preset("peak", "Peak Time", Q, 1.0, 1.5, L("chase", count=4, tail=0.3), L("festival"), L("bpm_sync", beats_per_cycle=2), [L("flash", amount=0.5), L("sparkle", density=0.4)]),
    _preset("festival", "Festival", Q, 1.0, 1.2, L("plasma", scale=1.5), L("festival"), L("energy", floor=0.3), [L("glitter", density=0.2)]),
    _preset("strobe", "Strobe", Q, 1.0, 1.0, L("solid"), L("white"), None, [L("strobe", rate=12, duty=0.3, white=True)]),
    _preset("black", "Black", Q, 0.0, 1.0, L("solid"), L("custom"), colors=["#000000", "#000000"]),
    # Sound: dynamic, wandering, music reactive
    _preset("sound_flow", "Sound Flow", S, 1.0, 1.0, L("sound_flow", rate=0.5), L("rainbow"), desc="Die Musik wandert als Farbband durch alle LEDs"),
    _preset("sound_flow_mid", "Sound Flow Mitte", S, 1.0, 1.0, L("sound_flow", rate=0.6, mirror=True), L("neon"), desc="Lautstärke läuft von der Mitte nach außen"),
    _preset("beat_runner", "Beat Runner", S, 1.0, 1.0, L("beat_chase", heads=1, step=0.12, tail=0.15), L("rainbow"), None, [L("sparkle", density=0.2)], desc="Lichtkopf springt mit jedem Beat"),
    _preset("bass_comets", "Bass Comets", S, 1.0, 1.0, L("beat_chase", heads=3, step=0.3, tail=0.25), L("club_blue"), None, [L("flash", amount=0.4)], desc="Drei Kometen, getrieben vom Beat"),
    _preset("equalizer", "Equalizer", S, 1.0, 1.0, L("spectrum", gain=1.4), L("rainbow"), desc="Spektrum über den Pfad"),
    _preset("equalizer_mirror", "Equalizer Mitte", S, 1.0, 1.0, L("spectrum", mirror=True, gain=1.5), L("festival"), desc="Spektrum gespiegelt"),
    _preset("vu_meter", "VU Meter", S, 1.0, 1.0, L("vu_meter"), L("gradient"), colors=["#00ff00", "#ff0000"], desc="Pegelanzeige grün → rot"),
    _preset("kick_ripple", "Kick Ripple", S, 1.0, 1.0, L("ripple", speed=0.9), L("neon"), None, [L("flash", amount=0.3)], desc="Jeder Kick sendet eine Welle durch den Raum"),
    _preset("kick_burst", "Kick Burst Mitte", S, 1.0, 1.0, L("ripple", speed=1.1, center=True), L("festival"), desc="Wellen aus der Raummitte"),
    _preset("meteors", "Meteors", S, 1.0, 1.0, L("meteors", count=4), L("ice"), None, [L("sparkle", density=0.15)], desc="Sternschnuppen bei jedem Beat"),
    _preset("meteor_storm", "Fire Meteors", S, 1.0, 1.0, L("meteors", count=8, tail=0.2), L("fire"), desc="Feuer-Meteoriten, schneller mit Energie"),
    _preset("sweep_height", "Raum-Sweep Höhe", S, 1.0, 1.0, L("sweep3d", axis=2, width=0.18), L("festival"), L("beat_boost"), desc="Lichtebene fährt auf und ab"),
    _preset("sweep_x", "Raum-Sweep Breite", S, 1.0, 1.0, L("sweep3d", axis=0, width=0.15), L("neon"), L("beat_boost"), desc="Lichtebene wandert durch den Raum"),
    _preset("rain", "Rain", S, 1.0, 1.0, L("rain", density=0.6), L("ocean"), desc="Tropfen fallen an stehenden Streifen"),
    _preset("color_wipe", "Color Wipe", S, 1.0, 1.0, L("color_wipe", speed=1.8), L("rainbow", repeat=1.0), desc="Neue Farbe wischt bei jedem Beat durch"),
    _preset("beat_wave", "Beat Wave", S, 1.0, 1.0, L("wave", cycles=1.5, sharpness=2), L("beat_rainbow"), L("beat_boost", boost=4), desc="Welle schiebt an, Farbe springt mit dem Beat"),
    _preset("bass_pulse", "Bass Pulse", S, 1.0, 1.0, L("pulse", rate=1, sharpness=1), L("club_blue"), L("band_follow", band=0, floor=0.1), desc="Nur Bassbereich steuert die Helligkeit"),
    _preset("snare_chase", "Snare Chase", S, 1.0, 1.0, L("chase", count=2, tail=0.3), L("festival"), L("snare_trigger", floor=0.35), [L("snare_flash")], desc="Snare-Treffer blitzen"),
    # Ambient
    _preset("aurora", "Aurora", A, 0.8, 0.5, L("plasma", scale=0.9), L("aurora"), desc="Fließende Polarlichter"),
    _preset("sunset", "Sunset", A, 0.7, 0.3, L("wave", cycles=0.7), L("sunset")),
    _preset("ocean", "Ocean", A, 0.8, 0.5, L("plasma", scale=1.2), L("ocean"), L("energy", floor=0.6)),
    _preset("starfield", "Starfield", A, 0.9, 1.0, L("starfield"), L("ice"), desc="Funkelnde Sterne"),
    _preset("breathe", "Breathe Warm", A, 0.6, 0.6, L("breathe"), L("warm_white")),
    _preset("lava", "Lava", A, 0.9, 0.6, L("fire", cooling=0.35, sparking=0.5), L("fire")),
    # Party
    _preset("police", "Police", P, 1.0, 1.0, L("police", rate=5), L("red_blue")),
    _preset("lightning", "Lightning", P, 1.0, 1.0, L("lightning"), L("white")),
    _preset("heartbeat", "Heartbeat", P, 1.0, 1.0, L("heartbeat"), L("fire")),
    _preset("kick_strobe", "Kick Strobe", P, 1.0, 1.0, L("solid"), L("white"), None, [L("beat_strobe")], desc="Weißer Blitz bei jedem Kick"),
    _preset("rainbow_chase", "Rainbow Chase", P, 1.0, 1.3, L("chase", count=3, tail=0.3), L("rainbow")),
    _preset("glitter_party", "Glitter Party", P, 1.0, 1.0, L("wave", cycles=2), L("candy"), L("beat_trigger", floor=0.4), [L("glitter", density=0.25)]),
    _preset("fire_dance", "Fire Dance", P, 1.0, 1.0, L("fire", sparking=0.8), L("fire"), L("energy", floor=0.5)),
    _preset("uv", "UV Blacklight", P, 1.0, 1.0, L("solid"), L("uv")),
]
