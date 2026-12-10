"""Thread-safe JSON persistence."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from .models import Device, Group, Playlist, Scene, Segment, Settings, VPath

COLLECTIONS: dict[str, type] = {
    "devices": Device,
    "segments": Segment,
    "groups": Group,
    "paths": VPath,
    "scenes": Scene,
    "playlists": Playlist,
}


class Store:
    def __init__(self, data_dir: Path):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file = self.dir / "state.json"
        self.lock = threading.RLock()
        self.items: dict[str, list[Any]] = {k: [] for k in COLLECTIONS}
        self.settings = Settings()
        self.revision = 0
        self._load()

    def _load(self) -> None:
        if not self.file.exists():
            return
        raw = json.loads(self.file.read_text())
        for key, model in COLLECTIONS.items():
            self.items[key] = [model.model_validate(x) for x in raw.get(key, [])]
        self.settings = Settings.model_validate(raw.get("settings", {}))

    def save(self) -> None:
        with self.lock:
            data = {k: [m.model_dump() for m in v] for k, v in self.items.items()}
            data["settings"] = self.settings.model_dump()
            tmp = self.file.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=1))
            os.replace(tmp, self.file)

    def list(self, kind: str) -> list[Any]:
        with self.lock:
            return list(self.items[kind])

    def get(self, kind: str, item_id: str) -> Any | None:
        with self.lock:
            return next((x for x in self.items[kind] if x.id == item_id), None)

    def put(self, kind: str, item: Any) -> Any:
        """Insert or replace by id."""
        with self.lock:
            lst = self.items[kind]
            for i, x in enumerate(lst):
                if x.id == item.id:
                    lst[i] = item
                    break
            else:
                lst.append(item)
            self._cleanup(kind)
            self.revision += 1
            self.save()
            return item

    def delete(self, kind: str, item_id: str) -> bool:
        with self.lock:
            before = len(self.items[kind])
            self.items[kind] = [x for x in self.items[kind] if x.id != item_id]
            if kind == "segments":
                self._cleanup("segments")
            changed = len(self.items[kind]) != before
            if changed:
                self.revision += 1
                self.save()
            return changed

    def reorder(self, kind: str, ids: list[str]) -> None:
        with self.lock:
            order = {i: n for n, i in enumerate(ids)}
            self.items[kind].sort(key=lambda x: order.get(x.id, len(order)))
            self.revision += 1
            self.save()

    def update_settings(self, **changes: Any) -> Settings:
        with self.lock:
            self.settings = self.settings.model_copy(update=changes)
            self.revision += 1
            self.save()
            return self.settings

    def _cleanup(self, kind: str) -> None:
        """Drop dangling segment references from groups and paths."""
        if kind != "segments":
            return
        ids = {s.id for s in self.items["segments"]}
        for g in self.items["groups"]:
            g.segment_ids = [i for i in g.segment_ids if i in ids]
        for p in self.items["paths"]:
            p.items = [i for i in p.items if i.segment_id in ids]
