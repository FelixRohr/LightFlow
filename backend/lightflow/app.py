"""FastAPI application: REST + WebSocket."""
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__
from .audio import list_devices
from .effects import catalog
from .engine import Engine
from .models import Device, Group, Scene, Segment, VPath
from .network import find_interface, list_interfaces
from .outputs import OUTPUTS
from .presets import PRESETS
from .store import COLLECTIONS, Store

STATIC = Path(__file__).parent / "static"


class SelectBody(BaseModel):
    id: str | None = None


class LiveBody(BaseModel):
    brightness: float | None = None  # scene brightness
    speed: float | None = None
    master: float | None = None
    blackout: bool | None = None


class ReorderBody(BaseModel):
    ids: list[str]


def create_app(data_dir: Path | None = None) -> FastAPI:
    data_dir = Path(data_dir or os.environ.get("LIGHTFLOW_DATA", Path.home() / ".local/share/lightflow"))
    store = Store(data_dir)
    engine = Engine(store, data_dir / "plugins")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await engine.start()
        yield
        await engine.stop()

    app = FastAPI(title="LightFlow", version=__version__, lifespan=lifespan)
    app.state.engine = engine
    app.state.store = store

    async def changed() -> None:
        engine.rebuild()
        await engine.broadcast({"type": "state", "rev": store.revision})

    def device_json(d: Device) -> dict:
        return d.model_dump()

    # ---- system ----------------------------------------------------------
    @app.get("/api/info")
    def info():
        return {"version": __version__, "outputs": sorted(OUTPUTS)}

    @app.get("/api/state")
    def state():
        st = store.settings
        return {
            "revision": store.revision,
            "settings": st.model_dump(exclude={"active_scene"}),
            "devices": [device_json(d) for d in store.list("devices")],
            "segments": [s.model_dump() for s in store.list("segments")],
            "groups": [g.model_dump() for g in store.list("groups")],
            "paths": [p.model_dump() for p in store.list("paths")],
            "scenes": [s.model_dump() for s in store.list("scenes")],
            "presets": [p.model_dump() for p in PRESETS],
            "playlists": [p.model_dump() for p in store.list("playlists")],
            "playlist": engine.playlist_status(),
            "active_scene": engine.scene.model_dump() if engine.scene else None,
            "blackout": engine.blackout,
            "output_error": engine.output_error,
            "total_pixels": engine.vps.total,
        }

    @app.get("/api/geometry")
    def geometry():
        return engine.vps.geometry()

    @app.get("/api/effects")
    def effects():
        return catalog()

    # ---- audio / network (always user selected) ---------------------------
    @app.get("/api/audio/devices")
    def audio_devices():
        return list_devices()

    @app.get("/api/audio/status")
    def audio_status():
        return {
            "device": store.settings.audio_device,
            "running": engine.capture.running,
            "error": engine.capture.error,
            "samplerate": engine.capture.samplerate,
            "features": engine.features,
        }

    @app.post("/api/audio/select")
    async def audio_select(body: SelectBody):
        if body.id and not any(d["id"] == body.id for d in list_devices()):
            raise HTTPException(404, "unknown audio device")
        store.update_settings(audio_device=body.id)
        engine.apply_settings(restart_discovery=False)
        await changed()
        return audio_status()

    @app.get("/api/network/interfaces")
    def interfaces():
        return list_interfaces()

    @app.post("/api/network/select")
    async def network_select(body: SelectBody):
        if body.id and find_interface(body.id) is None:
            raise HTTPException(404, "unknown interface")
        store.update_settings(network_interface=body.id)
        engine.apply_settings()
        await changed()
        return {"interface": body.id, "error": engine.output_error}

    # ---- discovery --------------------------------------------------------
    @app.get("/api/discovery")
    def discovery():
        return {"scanning": engine.discovery.scanning, "results": engine.discovery.results()}

    @app.post("/api/discovery/scan")
    async def discovery_scan():
        await engine.discovery.rescan()
        return {"scanning": engine.discovery.scanning}

    # ---- generic CRUD -------------------------------------------------------
    def crud(kind: str, model: type):
        base = f"/api/{kind}"

        @app.get(base, name=f"list_{kind}")
        def _list():
            return [m.model_dump() for m in store.list(kind)]

        @app.post(base, name=f"create_{kind}")
        async def _create(item: model):  # type: ignore[valid-type]
            if kind == "scenes":
                item.builtin = False
            store.put(kind, item)
            await changed()
            return item.model_dump()

        @app.put(base + "/{item_id}", name=f"update_{kind}")
        async def _update(item_id: str, item: model):  # type: ignore[valid-type]
            if store.get(kind, item_id) is None:
                raise HTTPException(404)
            item.id = item_id
            store.put(kind, item)
            if kind == "scenes" and engine.scene and engine.scene.id == item_id:
                engine.activate(item)
            await changed()
            return item.model_dump()

        @app.delete(base + "/{item_id}", name=f"delete_{kind}")
        async def _delete(item_id: str):
            if not store.delete(kind, item_id):
                raise HTTPException(404)
            await changed()
            return {"ok": True}

        @app.post(base + "/reorder", name=f"reorder_{kind}")
        async def _reorder(body: ReorderBody):
            store.reorder(kind, body.ids)
            await changed()
            return {"ok": True}

    for kind, model in COLLECTIONS.items():
        crud(kind, model)

    # ---- scenes / live control ------------------------------------------------
    def find_scene(scene_id: str) -> Scene:
        s = engine.find_scene(scene_id)
        if s is None:
            raise HTTPException(404, "scene not found")
        return s

    @app.post("/api/scenes/{scene_id}/activate")
    async def activate(scene_id: str):
        engine.stop_playlist()
        engine.activate(find_scene(scene_id))
        store.update_settings(active_scene=engine.scene)
        await changed()
        return engine.scene.model_dump()

    @app.put("/api/live/scene")
    async def live_scene(scene: Scene):
        """Apply an edited (unsaved) scene to the output immediately."""
        engine.stop_playlist()
        engine.activate(scene)
        store.update_settings(active_scene=engine.scene)
        await engine.broadcast({"type": "state", "rev": store.revision})
        return engine.scene.model_dump()

    @app.post("/api/scenes/{scene_id}/preview")
    async def preview(scene_id: str):
        engine.set_preview(find_scene(scene_id))
        return {"preview": scene_id}

    @app.delete("/api/preview")
    async def preview_clear():
        engine.set_preview(None)
        return {"ok": True}

    @app.post("/api/playlists/stop")
    async def playlist_stop():
        engine.stop_playlist()
        await engine.broadcast({"type": "state", "rev": store.revision})
        return {"ok": True}

    @app.post("/api/playlists/next")
    async def playlist_next():
        engine.pl_step(1)
        return {"ok": True}

    @app.post("/api/playlists/prev")
    async def playlist_prev():
        engine.pl_step(-1)
        return {"ok": True}

    @app.post("/api/playlists/{pl_id}/play")
    async def playlist_play(pl_id: str):
        pl = store.get("playlists", pl_id)
        if pl is None:
            raise HTTPException(404)
        if not engine.play_playlist(pl):
            raise HTTPException(400, "playlist has no valid scenes")
        return engine.playlist_status()

    @app.post("/api/live")
    async def live(body: LiveBody):
        if body.master is not None:
            store.update_settings(master_brightness=max(0.0, min(1.0, body.master)))
        if body.blackout is not None:
            engine.blackout = body.blackout
        if engine.scene is not None and (body.brightness is not None or body.speed is not None):
            if body.brightness is not None:
                engine.scene.brightness = max(0.0, min(1.0, body.brightness))
            if body.speed is not None:
                engine.scene.speed = max(0.0, min(8.0, body.speed))  # runtime shares this object
        await engine.broadcast({"type": "state", "rev": store.revision})
        return {"ok": True}

    @app.put("/api/settings/fps")
    async def set_fps(body: dict):
        store.update_settings(fps=int(body.get("fps", 60)))
        return {"fps": store.settings.fps}

    # ---- websocket ------------------------------------------------------------------
    @app.websocket("/ws")
    async def ws(ws: WebSocket):
        await ws.accept()
        engine.clients.add(ws)
        try:
            while True:
                await ws.receive_text()  # keep-alive; telemetry is pushed by the engine
        except WebSocketDisconnect:
            pass
        finally:
            engine.clients.discard(ws)

    # ---- frontend ------------------------------------------------------------------
    if STATIC.is_dir():
        app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            f = (STATIC / path).resolve()
            if path and f.is_file() and STATIC.resolve() in f.parents:
                return FileResponse(f)
            return FileResponse(STATIC / "index.html")

    return app
