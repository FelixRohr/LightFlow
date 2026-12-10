"""Pydantic data models persisted by the store and exchanged via the REST API."""
from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

Protocol = Literal["artnet", "ddp", "wled", "sacn"]


def new_id() -> str:
    return uuid.uuid4().hex[:10]


class Device(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str
    ip: str
    protocol: Protocol = "artnet"
    controller_type: str = "generic"
    pixel_count: int = Field(default=0, ge=0)
    online: bool | None = None  # runtime status, None = unknown


class Segment(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str
    controller: str = ""  # Device.id
    protocol: Protocol | None = None  # None = use the device protocol
    universe: int = Field(default=0, ge=0, le=32767)
    start_channel: int = Field(default=1, ge=1, le=512)
    pixel_count: int = Field(default=10, ge=1, le=100000)
    direction: Literal["forward", "reverse"] = "forward"
    rotation: float = 0.0  # yaw, degrees around the vertical (Z) axis
    rotation_x: float = 0.0  # roll, degrees around the strip's own X axis
    rotation_y: float = 0.0  # pitch, degrees; -90 = standing upright, +90 = hanging down
    position: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0], min_length=3, max_length=3)
    scale: float = Field(default=1.0, gt=0)
    shape: Literal["linear", "rectangle", "custom"] = "linear"
    length: float = Field(default=1.0, gt=0)  # linear, metres
    width: float = Field(default=1.0, gt=0)  # rectangle
    height: float = Field(default=0.5, gt=0)  # rectangle
    points: list[list[float]] = Field(default_factory=list)  # custom path [[x, y], ...]
    color_order: Literal["RGB", "RBG", "GRB", "GBR", "BRG", "BGR"] = "RGB"


class Group(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str
    segment_ids: list[str] = Field(default_factory=list)


class PathItem(BaseModel):
    segment_id: str
    reverse: bool = False


class VPath(BaseModel):
    """Virtual animation route through several segments."""

    id: str = Field(default_factory=new_id)
    name: str
    items: list[PathItem] = Field(default_factory=list)


class LayerSpec(BaseModel):
    type: str
    params: dict[str, float | int | bool | str] = Field(default_factory=dict)


class EffectSpec(BaseModel):
    motion: LayerSpec = LayerSpec(type="wave")
    color: LayerSpec = LayerSpec(type="rainbow")
    audio: LayerSpec = LayerSpec(type="none")
    overlays: list[LayerSpec] = Field(default_factory=list)


class Target(BaseModel):
    kind: Literal["all", "segment", "group", "path"] = "all"
    id: str | None = None


class Scene(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str
    effect: EffectSpec = Field(default_factory=EffectSpec)
    colors: list[str] = Field(default_factory=lambda: ["#ff00aa", "#00aaff"])
    brightness: float = Field(default=1.0, ge=0, le=1)
    speed: float = Field(default=1.0, ge=0, le=8)
    targets: list[Target] = Field(default_factory=lambda: [Target()])
    builtin: bool = False
    category: str = "Eigene"
    description: str = ""


class Settings(BaseModel):
    audio_device: str | None = None  # never chosen automatically
    network_interface: str | None = None  # never chosen automatically
    fps: int = Field(default=60, ge=30, le=60)
    master_brightness: float = Field(default=1.0, ge=0, le=1)
    active_scene: Scene | None = None


class PlaylistItem(BaseModel):
    scene_id: str  # preset id or stored scene id
    duration: float = Field(default=30.0, gt=0)
    unit: Literal["seconds", "beats"] = "seconds"


class Playlist(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str
    items: list[PlaylistItem] = Field(default_factory=list)
    loop: bool = True
    shuffle: bool = False
