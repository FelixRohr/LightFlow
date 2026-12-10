"""Effect layer registry. Effects work exclusively on virtual pixels."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

KINDS = ("motion", "color", "audio", "overlay")
REGISTRY: dict[str, dict[str, type]] = {k: {} for k in KINDS}


def param(default: float | bool, lo: float = 0.0, hi: float = 1.0, label: str = "") -> dict:
    return {"default": default, "min": lo, "max": hi, "label": label}


def register(kind: str, effect_id: str, label: str, params: dict[str, dict] | None = None) -> Callable:
    def deco(cls: type) -> type:
        cls.id, cls.label, cls.params = effect_id, label, params or {}
        REGISTRY[kind][effect_id] = cls
        return cls

    return deco


@dataclass
class Ctx:
    """Per-target render context."""

    n: int
    t: np.ndarray  # 0..1 progress along the target (crosses segment borders)
    pos: np.ndarray  # (n,3) normalised installation coordinates
    time: float = 0.0  # speed-scaled animation phase
    clock: float = 0.0  # wall clock seconds
    dt: float = 0.016
    audio: dict[str, Any] = field(default_factory=dict)
    colors: list[tuple[float, float, float]] = field(default_factory=list)


class Layer:
    id = ""
    label = ""
    params: dict[str, dict] = {}

    def __init__(self, n: int, params: dict | None = None):
        self.n = n
        self.p = {k: spec["default"] for k, spec in self.params.items()}
        self.p.update({k: v for k, v in (params or {}).items() if k in self.params})
        self.rng = np.random.default_rng()


def catalog() -> dict:
    return {
        kind: [
            {"id": c.id, "label": c.label, "params": c.params}
            for c in REGISTRY[kind].values()
        ]
        for kind in KINDS
    }
