import numpy as np
import pytest
from fastapi.testclient import TestClient

from lightflow.app import create_app
from lightflow.audio import AudioAnalyzer, DemoSource
from lightflow.effects import SceneRuntime
from lightflow.models import Group, PathItem, Segment, Target, VPath
from lightflow.outputs.artnet import artdmx
from lightflow.outputs.ddp import ddp_packet
from lightflow.outputs.sacn import e131_packet
from lightflow.presets import PRESETS
from lightflow.vps import VirtualPixelSpace


def make_vps():
    segs = [
        Segment(id="a", name="A", pixel_count=60, universe=0, position=[0, 0, 0]),
        Segment(id="b", name="B", pixel_count=40, universe=3, position=[1, 0, 0], direction="reverse"),
        Segment(id="c", name="C", pixel_count=20, shape="rectangle", position=[2, 0, 0]),
    ]
    groups = [Group(id="g", name="G", segment_ids=["a", "c"])]
    paths = [VPath(id="p", name="P", items=[PathItem(segment_id="c"), PathItem(segment_id="a", reverse=True)])]
    return VirtualPixelSpace(segs, groups, paths)


def test_vps_offsets_and_targets():
    v = make_vps()
    assert v.total == 120
    assert v.slots["b"].start == 60
    assert len(v.target_indices(Target(kind="group", id="g"))) == 80
    p = v.target_indices(Target(kind="path", id="p"))
    assert len(p) == 80 and p[0] == 100 and p[20] == 59  # crosses segments, a reversed
    assert len(v.target_indices(Target(kind="all"))) == 120


def test_reverse_direction_flips_virtual_positions():
    v = make_vps()
    b = v.positions[60:100]
    assert b[0, 0] > b[-1, 0]


def test_effects_render_all_presets_and_paths():
    v = make_vps()
    frame = np.zeros((v.total, 3))
    feats = {"bands": {"sub_bass": 0.8, "mid": 0.4}, "energy": 0.5, "level": 0.5, "beat": True, "kick": True, "snare": True,
             "beat_env": 1.0, "kick_env": 1.0, "snare_env": 1.0, "bpm": 128.0, "spectrum": list(np.linspace(0, 1, 32))}
    for scene in PRESETS:
        scene = scene.model_copy(update={"targets": [Target(kind="path", id="p")]})
        rt = SceneRuntime(scene, v)
        for i in range(40):
            rt.render(frame, {**feats, "beat": i % 5 == 0, "kick": i % 7 == 0}, 0.016, i * 0.016)
        assert np.isfinite(frame).all() and frame.min() >= 0 and frame.max() <= 1.0001
        assert frame[:20].sum() == 0 or scene.id != "black"  # path covers c + a only
    assert frame[60:100].sum() == 0  # b is not part of the path


def test_3d_rotation_upright_and_hanging():
    seg = Segment(id="u", name="U", pixel_count=10, rotation_y=-90, position=[1, 2, 0.5], length=2)
    pos = VirtualPixelSpace([seg], [], []).positions
    assert np.ptp(pos[:, 2]) > 1.5 and np.ptp(pos[:, 0]) < 1e-6
    hang = VirtualPixelSpace([seg.model_copy(update={"rotation_y": 90, "position": [1, 2, 2.5]})], [], []).positions
    assert hang[:, 2].max() <= 2.5 + 1e-6 and hang[:, 2].min() < 1


def test_black_preset_is_dark():
    v = make_vps()
    frame = np.zeros((v.total, 3))
    SceneRuntime(next(p for p in PRESETS if p.id == "black"), v).render(frame, {}, 0.016, 0)
    assert frame.sum() == 0


def test_bpm_and_beat_detection():
    src = DemoSource(124.0)
    an = AudioAnalyzer(44100)
    hop = 735
    pos, beats, kicks, last = 0, 0, 0, None
    for i in range(60 * 14):
        an.feed(src.render(pos, hop))
        pos += hop
        f = an.analyze(i / 60)
        beats += f["beat"]
        kicks += f["kick"]
        last = f
    assert last["bpm"] and abs(last["bpm"] - 124) < 3
    expected = 14 * 124 / 60
    assert 0.6 * expected < beats < 1.5 * expected
    assert kicks > 10
    assert last["bands"]["sub_bass"] > 0 or last["bands"]["low_mid"] > 0


def test_silence_has_no_beats():
    an = AudioAnalyzer()
    for i in range(200):
        an.feed(np.zeros(735, dtype=np.float32))
        f = an.analyze(i / 60)
        assert not f["beat"] and f["bpm"] is None


def test_packets():
    p = artdmx(1, 3, b"\x01\x02\x03")
    assert p[:8] == b"Art-Net\0" and p[8:10] == b"\x00\x50" and p[14] == 3 and p[16:18] == b"\x00\x04"
    d = ddp_packet(1, 1440, b"x" * 10, True)
    assert d[0] == 0x41 and int.from_bytes(d[4:8], "big") == 1440 and int.from_bytes(d[8:10], "big") == 10
    e = e131_packet(5, 1, b"\x00" * 512)
    assert len(e) == 638 and e[4:16] == b"ASC-E1.17\0\0\0"


@pytest.fixture()
def client(tmp_path):
    with TestClient(create_app(tmp_path)) as c:
        yield c


def test_api_flow(client, tmp_path):
    st = client.get("/api/state").json()
    assert st["settings"]["audio_device"] is None and st["settings"]["network_interface"] is None
    assert st["output_error"] == "No network interface selected"
    assert len([p for p in st["presets"] if p["category"] == "Quick"]) == 7
    assert len(st["presets"]) > 30
    dev = client.post("/api/devices", json={"name": "ESP A", "ip": "127.0.0.1", "protocol": "ddp", "pixel_count": 100}).json()
    seg = client.post("/api/segments", json={"name": "Pult Links", "controller": dev["id"], "pixel_count": 30, "universe": 0}).json()
    seg2 = client.post("/api/segments", json={"name": "Pult Rechts", "controller": dev["id"], "pixel_count": 30, "universe": 1}).json()
    client.post("/api/paths", json={"name": "Path A", "items": [{"segment_id": seg["id"]}, {"segment_id": seg2["id"]}]})
    geo = client.get("/api/geometry").json()
    assert geo["total"] == 60
    assert client.post("/api/scenes/party/activate").json()["id"] == "party"
    assert client.post("/api/audio/select", json={"id": "demo:synthetic"}).json()["running"]
    assert client.post("/api/live", json={"brightness": 0.4, "blackout": True}).status_code == 200
    with client.websocket_connect("/ws") as ws:
        msgs = [ws.receive_json() for _ in range(3)]
        assert any(m["type"] == "frame" for m in msgs)
    assert client.delete(f"/api/segments/{seg['id']}").status_code == 200
    paths = client.get("/api/paths").json()
    assert len(paths[0]["items"]) == 1  # dangling reference removed
    assert "motion" in client.get("/api/effects").json()
    # persisted
    assert (tmp_path / "state.json").exists()


def test_playlist_and_preview(client):
    client.post("/api/segments", json={"name": "S", "pixel_count": 10})
    pl = client.post("/api/playlists", json={"name": "L", "items": [
        {"scene_id": "party", "duration": 0.1}, {"scene_id": "lounge", "duration": 30}]}).json()
    assert client.post(f"/api/playlists/{pl['id']}/play").json()["index"] == 0
    eng = client.app.state.engine
    assert eng.scene.id == "party"
    eng.pl_started -= 1
    eng.tick(__import__("time").monotonic(), 0.016)
    assert eng.scene.id == "lounge" and eng.playlist_status()["index"] == 1
    client.post("/api/playlists/next")
    assert eng.scene.id == "party"  # loops
    client.post("/api/scenes/aurora/activate")
    assert client.get("/api/state").json()["playlist"] is None
    assert client.post("/api/scenes/sound_flow/preview").status_code == 200
    eng.tick(__import__("time").monotonic(), 0.016)
    assert eng.preview.shape == (10, 3)
    client.delete("/api/preview")
    assert eng.preview_runtime is None
