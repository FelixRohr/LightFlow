"""Virtual Pixel Space (VPS).

Every physical LED gets a global virtual pixel index. Effects only ever see
virtual pixels; universes, channels and protocols appear solely in the output
translation (see ``Engine``).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .models import Group, Segment, Target, VPath


def _polyline(points: np.ndarray, n: int, closed: bool = False) -> np.ndarray:
    """Place n points equidistantly along a polyline (n,2|3)."""
    if closed:
        points = np.vstack([points, points[:1]])
    seg = np.linalg.norm(np.diff(points, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    total = cum[-1]
    if n == 1 or total <= 0:
        return np.repeat(points[:1], n, axis=0)
    s = np.linspace(0, total, n, endpoint=not closed)
    return np.stack([np.interp(s, cum, points[:, d]) for d in range(points.shape[1])], axis=1)


def rotation_matrix(rx: float, ry: float, rz: float) -> np.ndarray:
    """R = Rz * Ry * Rx (degrees); identical to three.js Euler order 'ZYX'."""
    ax, ay, az = np.deg2rad([rx, ry, rz])
    cx, sx, cy, sy, cz, sz = np.cos(ax), np.sin(ax), np.cos(ay), np.sin(ay), np.cos(az), np.sin(az)
    rx_ = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry_ = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz_ = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return rz_ @ ry_ @ rx_


def segment_positions(seg: Segment) -> np.ndarray:
    """World positions (n,3) of the physical pixels in physical order."""
    n = seg.pixel_count
    if seg.shape == "rectangle":
        w, h = seg.width, seg.height
        corners = np.array([[0, 0], [w, 0], [w, h], [0, h]], dtype=float)
        local = _polyline(corners, n, closed=True)
    elif seg.shape == "custom" and len(seg.points) >= 2:
        local = _polyline(np.array(seg.points, dtype=float)[:, :2], n)
    else:
        local = _polyline(np.array([[0, 0], [seg.length, 0]], dtype=float), n)
    local3 = np.column_stack([local * seg.scale, np.zeros(n)])
    return local3 @ rotation_matrix(seg.rotation_x, seg.rotation_y, seg.rotation).T + np.array(seg.position, dtype=float)


@dataclass
class SegmentSlot:
    segment: Segment
    start: int
    count: int


class VirtualPixelSpace:
    def __init__(self, segments: list[Segment], groups: list[Group], paths: list[VPath]):
        self.segments = segments
        self.groups = {g.id: g for g in groups}
        self.paths = {p.id: p for p in paths}
        self.slots: dict[str, SegmentSlot] = {}
        pos: list[np.ndarray] = []
        start = 0
        for seg in segments:
            phys = segment_positions(seg)
            # virtual order follows the segment direction
            virt = phys[::-1] if seg.direction == "reverse" else phys
            self.slots[seg.id] = SegmentSlot(seg, start, seg.pixel_count)
            pos.append(virt)
            start += seg.pixel_count
        self.total = start
        self.positions = np.vstack(pos) if pos else np.zeros((0, 3))
        if self.total:
            lo, hi = self.positions.min(axis=0), self.positions.max(axis=0)
            span = np.where(hi - lo > 1e-9, hi - lo, 1.0)
            self.normalized = (self.positions - lo) / span
        else:
            self.normalized = self.positions

    def segment_indices(self, seg_id: str) -> np.ndarray:
        slot = self.slots.get(seg_id)
        if slot is None:
            return np.zeros(0, dtype=np.int64)
        return np.arange(slot.start, slot.start + slot.count)

    def path_indices(self, path: VPath) -> np.ndarray:
        """Concatenate segments - universe/controller/protocol boundaries are irrelevant."""
        parts = []
        for item in path.items:
            idx = self.segment_indices(item.segment_id)
            parts.append(idx[::-1] if item.reverse else idx)
        return np.concatenate(parts) if parts else np.zeros(0, dtype=np.int64)

    def group_indices(self, group: Group) -> np.ndarray:
        parts = [self.segment_indices(s) for s in group.segment_ids]
        return np.concatenate(parts) if parts else np.zeros(0, dtype=np.int64)

    def target_indices(self, target: Target) -> np.ndarray:
        if target.kind == "segment" and target.id:
            return self.segment_indices(target.id)
        if target.kind == "group" and target.id in self.groups:
            return self.group_indices(self.groups[target.id])
        if target.kind == "path" and target.id in self.paths:
            return self.path_indices(self.paths[target.id])
        if target.kind == "all":
            return np.arange(self.total)
        return np.zeros(0, dtype=np.int64)

    def geometry(self) -> dict:
        segs = []
        for seg in self.segments:
            slot = self.slots[seg.id]
            p = self.positions[slot.start : slot.start + slot.count]
            segs.append(
                {
                    "id": seg.id,
                    "name": seg.name,
                    "offset": slot.start,
                    "count": slot.count,
                    "positions": np.round(p, 3).tolist(),
                }
            )
        return {"total": self.total, "segments": segs}
